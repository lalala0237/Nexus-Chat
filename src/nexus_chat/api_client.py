import httpx

DEFAULT_MODEL = "gpt-3.5-turbo"
VALID_ROLES = ("system", "user", "assistant")


def build_endpoint(base_url: str) -> str:
    """根据 base_url 拼接聊天补全接口地址，避免出现 /v1/v1/..."""
    base = base_url.rstrip("/")
    if base.endswith("/v1"):
        return f"{base}/chat/completions"
    return f"{base}/v1/chat/completions"


class APIClient:
    def __init__(
        self,
        api_key: str,
        base_url: str,
        model: str = DEFAULT_MODEL,
        timeout: float = 60.0,
    ):
        """
        初始化 API 客户端。

        :param api_key: API 密钥
        :param base_url: API 基础地址 (例如: https://apihub.agnes-ai.com)
        :param model: 要使用的模型名称
        :param timeout: 单次请求超时时间（秒）
        """
        self.api_key = api_key.strip()
        self.base_url = base_url.rstrip("/")
        self.model = model or DEFAULT_MODEL
        self.timeout = timeout

        self.client = httpx.AsyncClient(
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            timeout=self.timeout,
        )

    @staticmethod
    def build_messages(prompt: str, history=None) -> list:
        """把历史消息和当前输入组装成 OpenAI 兼容的 messages 列表。"""
        messages = []
        for item in history or []:
            if not isinstance(item, dict):
                continue
            role = item.get("role")
            content = item.get("content")
            if role in VALID_ROLES and isinstance(content, str) and content:
                messages.append({"role": role, "content": content})
        messages.append({"role": "user", "content": prompt})
        return messages

    async def send_message(self, prompt: str, history=None) -> str:
        """发送消息到自定义 API 并返回助手回复。

        出错时抛出 RuntimeError，由界面层统一展示。
        """
        payload = {
            "model": self.model,
            "messages": self.build_messages(prompt, history),
        }
        url = build_endpoint(self.base_url)

        try:
            response = await self.client.post(url, json=payload)
            response.raise_for_status()
        except httpx.HTTPStatusError as e:
            body = e.response.text[:300]
            raise RuntimeError(
                f"API 请求失败 (HTTP {e.response.status_code}): {body}"
            ) from e
        except httpx.RequestError as e:
            raise RuntimeError(f"无法连接到 API 服务: {e}") from e

        try:
            data = response.json()
            content = data["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as e:
            preview = str(response.text)[:200]
            raise RuntimeError(f"API 响应格式无法解析: {preview}") from e

        if content is None:
            raise RuntimeError("API 返回了空内容")
        return str(content)

    async def close(self):
        await self.client.aclose()
