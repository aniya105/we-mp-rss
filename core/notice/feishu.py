import requests
import json
import re
import base64
import io
import time
import threading
from core.config import cfg

_token_cache = {"token": None, "expires_at": 0}
_token_lock = threading.Lock()


def _get_tenant_access_token(app_id, app_secret):
    """带缓存的 tenant_access_token 获取"""
    with _token_lock:
        now = time.time()
        if _token_cache["token"] and _token_cache["expires_at"] > now + 60:
            return _token_cache["token"]

        url = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
        try:
            resp = requests.post(
                url, json={"app_id": app_id, "app_secret": app_secret}, timeout=10
            )
            result = resp.json()
            if result.get("code") != 0:
                raise ValueError(f"获取飞书token失败: {result}")

            token = result.get("tenant_access_token")
            expire = result.get("expire", 7200)
            _token_cache["token"] = token
            _token_cache["expires_at"] = now + expire
            return token
        except Exception as e:
            print(f"获取飞书token失败: {e}")
            raise


def _upload_image(token, image_source):
    """
    上传图片到飞书获取 image_key。
    支持三种来源：
      - data:image/...;base64,...  字符串
      - http(s)://...              URL
      - /path/to/image.png         本地文件路径
    """
    url = "https://open.feishu.cn/open-apis/im/v1/images"
    headers = {"Authorization": f"Bearer {token}"}

    try:
        if isinstance(image_source, str) and image_source.startswith("data:image"):
            base64_data = image_source.split(",")[1]
            image_bytes = base64.b64decode(base64_data)
            files = {"image": ("image.png", io.BytesIO(image_bytes), "image/png")}
        elif isinstance(image_source, str) and image_source.startswith(
            ("http://", "https://")
        ):
            img_resp = requests.get(image_source, timeout=10)
            img_resp.raise_for_status()
            content_type = img_resp.headers.get("Content-Type", "image/png")
            ext = content_type.split("/")[-1] if "/" in content_type else "png"
            files = {
                "image": (
                    f"image.{ext}",
                    io.BytesIO(img_resp.content),
                    content_type,
                )
            }
        else:
            files = {"image": open(image_source, "rb")}

        resp = requests.post(
            url, headers=headers, files=files, data={"image_type": "message"}, timeout=10
        )
        result = resp.json()
        if result.get("code") != 0:
            raise ValueError(f"上传图片失败: {result}")
        return result.get("data", {}).get("image_key")
    except Exception as e:
        print(f"上传飞书图片失败: {e}")
        raise


def send_feishu_message(webhook_url, title, text):
    """
    发送飞书消息。若配置了开放平台凭证，自动提取并上传图片，使用 interactive 卡片渲染。
    未配置或上传失败时回退到 markdown 方式。
    """
    headers = {"Content-Type": "application/json"}
    notice_cfg = cfg.get("notice", {}) or {}
    app_id = notice_cfg.get("feishu_app_id", "")
    app_secret = notice_cfg.get("feishu_app_secret", "")

    elements = []

    # 尝试提取并上传图片
    if app_id and app_secret:
        img_match = re.search(
            r"!\[.*?\]\((data:image/[^;]+;base64,[^)]+)\)", text
        )
        if not img_match:
            img_match = re.search(r"!\[.*?\]\((https?://[^)]+)\)", text)

        if img_match:
            try:
                token = _get_tenant_access_token(app_id, app_secret)
                image_key = _upload_image(token, img_match.group(1))
                elements.append(
                    {
                        "tag": "img",
                        "img_key": image_key,
                        "mode": "fit_horizontal",
                        "alt": {
                            "tag": "plain_text",
                            "content": "微信授权二维码",
                        },
                    }
                )
            except Exception as e:
                print(f"飞书图片上传失败，回退到markdown: {e}")

    # 清理 text 中的 markdown 图片引用，保留纯文本
    clean_text = re.sub(r"!\[.*?\]\([^)]+\)", "", text).strip()
    if clean_text:
        elements.append(
            {"tag": "div", "text": {"content": clean_text, "tag": "lark_md"}}
        )

    data = {
        "msg_type": "interactive",
        "card": {
            "config": {"wide_screen_mode": True, "enable_forward": True},
            "header": {
                "template": "blue",
                "title": {"content": title, "tag": "plain_text"},
            },
            "elements": elements,
        },
    }

    try:
        response = requests.post(
            url=webhook_url, headers=headers, data=json.dumps(data)
        )
        print(response.text)
    except Exception as e:
        print("飞书通知发送失败", e)
