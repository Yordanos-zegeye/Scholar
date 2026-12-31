from app.llm.gemini import _clean_schema_for_gemini, _to_gemini_contents, _to_gemini_tools
from app.llm import provider


def test_clean_schema_for_gemini_converts_nullable_unions():
    raw = {
        "type": "object",
        "properties": {
            "covers_tuition": {"type": ["boolean", "null"]},
            "deadline_date": {"type": ["string", "null"]},
            "items": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["covers_tuition"],
    }
    cleaned = _clean_schema_for_gemini(raw)
    assert cleaned["type"] == "OBJECT"
    assert cleaned["properties"]["covers_tuition"] == {"type": "BOOLEAN", "nullable": True}
    assert cleaned["properties"]["deadline_date"] == {"type": "STRING", "nullable": True}
    assert cleaned["properties"]["items"]["type"] == "ARRAY"


def test_to_gemini_contents_and_tools():
    sys_text, contents = _to_gemini_contents(
        [
            {"role": "system", "content": "Be strict."},
            {"role": "user", "content": "Check Chevening."},
            {
                "role": "assistant",
                "content": "",
                "tool_calls": [{"function": {"name": "search_scholarships", "arguments": {"country": "GB"}}}],
            },
            {"role": "tool", "name": "search_scholarships", "content": '{"count": 1}'},
        ]
    )
    assert sys_text == "Be strict."
    assert contents[0]["role"] == "user"
    assert contents[1]["role"] == "model"
    assert contents[1]["parts"][0]["functionCall"]["name"] == "search_scholarships"
    assert contents[2]["parts"][0]["functionResponse"]["response"] == {"count": 1}

    g_tools = _to_gemini_tools(
        [
            {
                "type": "function",
                "function": {
                    "name": "ping",
                    "description": "Ping test",
                    "parameters": {"type": "object", "properties": {"x": {"type": "string"}}},
                },
            }
        ]
    )
    assert g_tools and g_tools[0]["functionDeclarations"][0]["name"] == "ping"


def test_active_provider_falls_back_to_ollama_without_key(monkeypatch):
    monkeypatch.setattr(provider.get_settings(), "llm_provider", "hybrid")
    monkeypatch.setattr(provider.gemini_client.settings, "gemini_api_key", "")
    assert provider.active_provider() == "ollama"
