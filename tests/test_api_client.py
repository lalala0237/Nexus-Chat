from nexus_chat.api_client import APIClient, build_endpoint


def test_build_endpoint_does_not_duplicate_v1():
    assert (
        build_endpoint("https://example.com")
        == "https://example.com/v1/chat/completions"
    )
    assert (
        build_endpoint("https://example.com/v1")
        == "https://example.com/v1/chat/completions"
    )
    assert (
        build_endpoint("https://example.com/v1/")
        == "https://example.com/v1/chat/completions"
    )


def test_build_messages_includes_history_and_current_prompt():
    messages = APIClient.build_messages(
        "hello again",
        history=[
            {"role": "user", "content": "hi"},
            {"role": "assistant", "content": "hello"},
        ],
    )
    assert messages == [
        {"role": "user", "content": "hi"},
        {"role": "assistant", "content": "hello"},
        {"role": "user", "content": "hello again"},
    ]


def test_build_messages_filters_invalid_entries():
    messages = APIClient.build_messages(
        "hi",
        history=[
            {"role": "tool", "content": "ignored"},
            {"role": "user", "content": ""},
            "not-a-dict",
        ],
    )
    assert messages == [{"role": "user", "content": "hi"}]
