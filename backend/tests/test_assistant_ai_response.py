from __future__ import annotations

import json

import httpx

from ruangkampus.config import Settings
from ruangkampus.services.assistant_ai_response import generate_grounded_assistant_message


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload


def configured_settings() -> Settings:
    return Settings(
        assistant_ai_enabled=True,
        assistant_ai_endpoint_url="https://openrouter.ai/api/v1/chat/completions",
        assistant_ai_model="google/gemma-4-26b-a4b-it:free",
        assistant_ai_api_key="test-only-secret",
        assistant_ai_timeout_seconds=2,
    )


def provider_response(content: str):
    return {"choices": [{"message": {"content": content}}]}


def test_rukka_generates_only_from_grounded_room_facts_and_redacts_identifiers(monkeypatch):
    captured = {}

    def fake_post(url, **kwargs):
        captured["url"] = url
        captured["body"] = kwargs["json"]
        captured["headers"] = kwargs["headers"]
        return FakeResponse(provider_response(json.dumps({
            "message": "Aku menemukan satu ruangan yang cocok. Ruang 301 memiliki kapasitas 30 orang dan fasilitas proyektor. Jadwalnya belum diverifikasi; kapan kamu ingin menggunakannya?"
        })))

    monkeypatch.setattr(httpx, "post", fake_post)
    answer = generate_grounded_assistant_message(
        message="Bro cari ruang 20 orang, NIM 2403045007, email test@example.com, telp 081234567890",
        intent="ROOM_SEARCH",
        deterministic_message="Aku menemukan satu ruangan yang sesuai.",
        filters={
            "faculty": "FTII",
            "building": "Building A",
            "min_capacity": 20,
            "facilities": ["Projector"],
            "date": None,
            "start_time": None,
            "end_time": None,
            "participant_count": 20,
        },
        rooms=[{
            "id": "private-internal-room-id",
            "room_name": "Ruang 301",
            "room_code": "RK-301",
            "faculty": "FTII",
            "building": "Building A",
            "floor": 3,
            "capacity": 30,
            "facilities": ["Projector"],
            "location_description": "Dekat lobby",
        }],
        alternative_slots=[],
        follow_up_questions=["Kapan tanggal dan jam pemakaiannya?"],
        availability_checked=False,
        settings=configured_settings(),
        adaptive_preferences=["Use a casual tone and keep answers concise."],
    )

    assert answer is not None
    assert "Ruang 301" in answer
    assert captured["url"] == "https://openrouter.ai/api/v1/chat/completions"
    assert captured["headers"]["Authorization"] == "Bearer test-only-secret"
    prompt = captured["body"]["messages"][1]["content"]
    assert "2403045007" not in prompt
    assert "081234567890" not in prompt
    assert "test@example.com" not in prompt
    assert "private-internal-room-id" not in prompt
    assert '"availability_checked":false' in prompt
    payload = json.loads(prompt)
    assert len(payload["language_hints"]) <= 8
    assert payload["response_preferences"] == ["Use a casual tone and keep answers concise."]
    assert captured["body"]["response_format"] == {"type": "json_object"}


def test_rukka_handles_smalltalk_with_short_whatsapp_style_reply(monkeypatch):
    captured = {}

    def fake_post(url, **kwargs):
        captured["body"] = kwargs["json"]
        return FakeResponse(provider_response(json.dumps({
            "message": "Woy juga 😄 Lagi butuh bantuan apa nih?"
        })))

    monkeypatch.setattr(httpx, "post", fake_post)
    answer = generate_grounded_assistant_message(
        message="Woy",
        intent="SMALLTALK",
        deterministic_message="Wkwk, aku asisten virtual RuangKampus.",
        filters={},
        rooms=[],
        alternative_slots=[],
        follow_up_questions=[],
        availability_checked=False,
        settings=configured_settings(),
    )

    assert answer == "Woy juga 😄 Lagi butuh bantuan apa nih?"
    request = captured["body"]
    assert request["max_tokens"] == 120
    assert len(request["messages"][0]["content"]) > 0
    assert "RUKKA AI" in request["messages"][0]["content"]
    assert "WhatsApp" in request["messages"][0]["content"]


def test_rukka_never_sends_private_reservation_intents_to_provider(monkeypatch):
    def fail_post(*args, **kwargs):
        raise AssertionError("private reservation intents must not reach the provider")

    monkeypatch.setattr(httpx, "post", fail_post)
    answer = generate_grounded_assistant_message(
        message="Tampilkan reservasi saya",
        intent="MY_RESERVATIONS",
        deterministic_message="Aku akan menampilkan reservasi milikmu.",
        filters={},
        rooms=[],
        alternative_slots=[],
        follow_up_questions=[],
        availability_checked=False,
        settings=configured_settings(),
    )
    assert answer is None


def test_rukka_falls_back_when_provider_times_out(monkeypatch):
    def timeout(*args, **kwargs):
        raise httpx.TimeoutException("provider timeout")

    monkeypatch.setattr(httpx, "post", timeout)
    answer = generate_grounded_assistant_message(
        message="Carikan ruang di FTII",
        intent="ROOM_SEARCH",
        deterministic_message="Aku menemukan dua ruangan.",
        filters={"faculty": "FTII"},
        rooms=[],
        alternative_slots=[],
        follow_up_questions=[],
        availability_checked=False,
        settings=configured_settings(),
    )
    assert answer is None


def test_rukka_does_not_call_provider_when_disabled(monkeypatch):
    def fail_post(*args, **kwargs):
        raise AssertionError("disabled provider must not be called")

    monkeypatch.setattr(httpx, "post", fail_post)
    answer = generate_grounded_assistant_message(
        message="Carikan ruang di FTII",
        intent="ROOM_SEARCH",
        deterministic_message="Aku menemukan dua ruangan.",
        filters={},
        rooms=[],
        alternative_slots=[],
        follow_up_questions=[],
        availability_checked=False,
        settings=Settings(assistant_ai_enabled=False),
    )
    assert answer is None


def test_openrouter_key_activates_default_model_and_authenticates_real_request_shape(monkeypatch):
    captured = {}

    def fake_post(url, **kwargs):
        captured["url"] = url
        captured["body"] = kwargs["json"]
        captured["headers"] = kwargs["headers"]
        return FakeResponse(provider_response(json.dumps({
            "message": "Ada tiga faktor yang perlu dipertimbangkan sebelum menentukan pilihan."
        })))

    monkeypatch.setattr(httpx, "post", fake_post)
    settings = Settings(_env_file=None, openrouter_api_key="sk-or-test-key")

    answer = generate_grounded_assistant_message(
        message="Menurutmu bagaimana cara memilih ruangan yang tepat?",
        intent="OUT_OF_SCOPE",
        deterministic_message="Aku bisa bantu pertimbangkan beberapa hal.",
        filters={},
        rooms=[],
        alternative_slots=[],
        follow_up_questions=[],
        availability_checked=False,
        settings=settings,
    )

    assert answer == "Ada tiga faktor yang perlu dipertimbangkan sebelum menentukan pilihan."
    assert captured["url"] == "https://openrouter.ai/api/v1/chat/completions"
    assert captured["headers"]["Authorization"] == "Bearer sk-or-test-key"
    assert captured["headers"]["X-OpenRouter-Title"] == "RuangKampus - RUKKA AI"
    assert captured["headers"]["HTTP-Referer"] == settings.public_app_url
    assert captured["body"]["model"] == "google/gemma-4-26b-a4b-it:free"
    assert captured["body"]["max_tokens"] == 512
    assert captured["body"]["reasoning_effort"] == "low"
    assert "response_format" not in captured["body"]


def test_rukka_provider_timeout_has_safe_floor_for_slow_free_models(monkeypatch):
    captured = {}

    def fake_post(url, **kwargs):
        captured["timeout"] = kwargs["timeout"]
        return FakeResponse(provider_response(json.dumps({
            "message": "Kita bisa membahas masalah ini dari beberapa sudut pandang."
        })))

    monkeypatch.setattr(httpx, "post", fake_post)
    settings = configured_settings()
    answer = generate_grounded_assistant_message(
        message="Bagaimana cara menyusun prioritas belajar?",
        intent="OUT_OF_SCOPE",
        deterministic_message="Aku bisa bantu berpikir.",
        filters={}, rooms=[], alternative_slots=[], follow_up_questions=[],
        availability_checked=False, settings=settings,
    )

    assert answer == "Kita bisa membahas masalah ini dari beberapa sudut pandang."
    assert captured["timeout"] == 3.0



def test_general_intent_accepts_plain_text_from_free_model_router(monkeypatch):
    expected = (
        "Sistem peminjaman yang adil perlu mempertimbangkan kebutuhan, "
        "aksesibilitas, kapasitas, serta pemerataan kesempatan mahasiswa."
    )

    def fake_post(url, **kwargs):
        return FakeResponse(provider_response(expected))

    monkeypatch.setattr(httpx, "post", fake_post)
    answer = generate_grounded_assistant_message(
        message="Menurutmu, bagaimana sistem peminjaman ruang yang adil?",
        intent="OUT_OF_SCOPE",
        deterministic_message="Aku fokus membantu urusan ruangan kampus.",
        filters={},
        rooms=[],
        alternative_slots=[],
        follow_up_questions=[],
        availability_checked=False,
        settings=configured_settings(),
    )

    assert answer == expected


def test_general_intent_accepts_openai_text_content_blocks(monkeypatch):
    expected = (
        "Ada beberapa pertimbangan penting, mulai dari kapasitas, "
        "aksesibilitas, kebutuhan kegiatan, sampai pemerataan jadwal."
    )

    def fake_post(url, **kwargs):
        return FakeResponse({
            "choices": [{
                "message": {
                    "content": [{"type": "text", "text": expected}]
                },
                "finish_reason": "stop",
            }]
        })

    monkeypatch.setattr(httpx, "post", fake_post)
    answer = generate_grounded_assistant_message(
        message="Jelaskan pertimbangan sistem peminjaman yang adil.",
        intent="OUT_OF_SCOPE",
        deterministic_message="Aku fokus membantu urusan ruangan kampus.",
        filters={},
        rooms=[],
        alternative_slots=[],
        follow_up_questions=[],
        availability_checked=False,
        settings=configured_settings(),
    )

    assert answer == expected


def test_general_intent_accepts_fenced_json_message(monkeypatch):
    expected = "Sistem yang adil perlu transparansi, akses setara, dan prioritas yang jelas."

    def fake_post(url, **kwargs):
        return FakeResponse(provider_response(f"```json\n{json.dumps({'message': expected})}\n```"))

    monkeypatch.setattr(httpx, "post", fake_post)
    answer = generate_grounded_assistant_message(
        message="Bagaimana sistem peminjaman yang adil?",
        intent="OUT_OF_SCOPE",
        deterministic_message="Aku fokus membantu urusan ruangan kampus.",
        filters={},
        rooms=[],
        alternative_slots=[],
        follow_up_questions=[],
        availability_checked=False,
        settings=configured_settings(),
    )

    assert answer == expected


def test_room_intent_rejects_plain_text_without_verified_json_envelope(monkeypatch):
    def fake_post(url, **kwargs):
        return FakeResponse(provider_response(
            "Ruang 301 tersedia dan dapat langsung kamu gunakan."
        ))

    monkeypatch.setattr(httpx, "post", fake_post)
    answer = generate_grounded_assistant_message(
        message="Cari ruang 20 orang.",
        intent="ROOM_SEARCH",
        deterministic_message="Aku perlu memeriksa data ruangan terlebih dahulu.",
        filters={"min_capacity": 20},
        rooms=[],
        alternative_slots=[],
        follow_up_questions=[],
        availability_checked=False,
        settings=configured_settings(),
    )

    assert answer is None


def test_general_reasoning_uses_larger_budget_and_low_reasoning_effort(monkeypatch):
    captured = {}

    def fake_post(url, **kwargs):
        captured["body"] = kwargs["json"]
        return FakeResponse(provider_response(json.dumps({
            "message": "Sistem yang adil perlu transparan dan mempertimbangkan kebutuhan mahasiswa."
        })))

    monkeypatch.setattr(httpx, "post", fake_post)
    answer = generate_grounded_assistant_message(
        message="Menurutmu, bagaimana sistem peminjaman ruang kampus yang adil?",
        intent="OUT_OF_SCOPE",
        deterministic_message="Aku fokus membantu urusan ruangan kampus.",
        filters={},
        rooms=[],
        alternative_slots=[],
        follow_up_questions=[],
        availability_checked=False,
        settings=configured_settings(),
    )

    assert answer is not None
    assert captured["body"]["max_tokens"] == 512
    assert captured["body"]["reasoning_effort"] == "low"
    assert "response_format" not in captured["body"]


def test_provider_context_is_limited_to_recent_short_turns(monkeypatch):
    captured = {}

    def fake_post(url, **kwargs):
        captured["body"] = kwargs["json"]
        return FakeResponse(provider_response(json.dumps({
            "message": "I can compare those options using the facts you shared."
        })))

    monkeypatch.setattr(httpx, "post", fake_post)
    context = [
        {"role": "user", "content": f"OLD-{index}-" + ("x" * 500)}
        for index in range(6)
    ]
    answer = generate_grounded_assistant_message(
        message="Please compare the options I described.",
        intent="OUT_OF_SCOPE",
        deterministic_message="I can compare the options.",
        filters={}, rooms=[], alternative_slots=[], follow_up_questions=[],
        availability_checked=False, settings=configured_settings(), context_messages=context,
    )

    assert answer is not None
    sent_context = captured["body"]["messages"][1]["content"]
    assert "OLD-0-" not in sent_context and "OLD-1-" not in sent_context
    assert all(f"OLD-{index}-" in sent_context for index in range(2, 6))
    history = sent_context.split("RIWAYAT PERCAKAPAN SEBELUMNYA", 1)[1].split(
        "PESAN TERBARU DAN FAKTA BACKEND:", 1
    )[0]
    history_lines = [line for line in history.splitlines() if line.startswith("[")]
    assert sum(map(len, history_lines)) <= 1200


def test_provider_response_with_excessive_repetition_is_rejected(monkeypatch):
    def fake_post(url, **kwargs):
        return FakeResponse(provider_response(json.dumps({"message": "room " * 145})))

    monkeypatch.setattr(httpx, "post", fake_post)
    answer = generate_grounded_assistant_message(
        message="Please answer briefly.", intent="OUT_OF_SCOPE",
        deterministic_message="I can help.", filters={}, rooms=[], alternative_slots=[],
        follow_up_questions=[], availability_checked=False, settings=configured_settings(),
    )
    assert answer is None


def test_per_user_provider_quota_prevents_ai_request(monkeypatch):
    monkeypatch.setattr(
        "ruangkampus.services.assistant_ai_response.check_assistant_ai_user_limit",
        lambda user_id: False,
    )

    def fail_post(*args, **kwargs):
        raise AssertionError("provider quota should stop the network request")

    monkeypatch.setattr(httpx, "post", fail_post)
    answer = generate_grounded_assistant_message(
        message="Help me think through a study room layout.", intent="OUT_OF_SCOPE",
        deterministic_message="I can help.", filters={}, rooms=[], alternative_slots=[],
        follow_up_questions=[], availability_checked=False,
        settings=configured_settings(), user_id="quota-test-user",
    )
    assert answer is None


def test_room_search_keeps_strict_json_output_and_small_budget(monkeypatch):
    captured = {}

    def fake_post(url, **kwargs):
        captured["body"] = kwargs["json"]
        return FakeResponse(provider_response(json.dumps({
            "message": "Aku menemukan satu ruangan dari data terverifikasi."
        })))

    monkeypatch.setattr(httpx, "post", fake_post)
    answer = generate_grounded_assistant_message(
        message="Cari ruang untuk 20 orang.",
        intent="ROOM_SEARCH",
        deterministic_message="Aku sedang memeriksa data ruangan.",
        filters={"min_capacity": 20},
        rooms=[],
        alternative_slots=[],
        follow_up_questions=[],
        availability_checked=False,
        settings=configured_settings(),
    )

    assert answer == "Aku menemukan satu ruangan dari data terverifikasi."
    assert captured["body"]["max_tokens"] == 320
    assert captured["body"]["response_format"] == {"type": "json_object"}
    assert "reasoning_effort" not in captured["body"]



def test_general_intent_handles_empty_content_after_token_limit(monkeypatch, caplog):
    def fake_post(url, **kwargs):
        return FakeResponse({
            "model": "sample/free-reasoning-model",
            "provider": "sample-provider",
            "choices": [{
                "message": {"content": None},
                "finish_reason": "length",
            }],
            "usage": {
                "completion_tokens": 2048,
                "completion_tokens_details": {"reasoning_tokens": 1980},
            },
        })

    monkeypatch.setattr(httpx, "post", fake_post)
    answer = generate_grounded_assistant_message(
        message="Menurutmu, bagaimana sistem peminjaman ruang kampus yang adil?",
        intent="OUT_OF_SCOPE",
        deterministic_message="Aku fokus membantu urusan ruangan kampus.",
        filters={},
        rooms=[],
        alternative_slots=[],
        follow_up_questions=[],
        availability_checked=False,
        settings=configured_settings(),
    )

    assert answer is None
    assert "finish_reason=length" in caplog.text
    assert "reasoning_tokens=1980" in caplog.text
    assert "sample/free-reasoning-model" in caplog.text



def test_rukka_uses_casual_student_friendly_dynamic_response_style(monkeypatch):
    captured = {}

    def fake_post(url, **kwargs):
        captured["body"] = kwargs["json"]
        return FakeResponse(provider_response(
            "Sistem yang adil perlu transparan dan memberi kesempatan yang setara."
        ))

    monkeypatch.setattr(httpx, "post", fake_post)
    answer = generate_grounded_assistant_message(
        message="Menurutmu gimana sistem pinjam ruang yang adil?",
        intent="OUT_OF_SCOPE",
        deterministic_message="Aku fokus membantu urusan ruangan kampus.",
        filters={},
        rooms=[],
        alternative_slots=[],
        follow_up_questions=[],
        availability_checked=False,
        settings=configured_settings(),
    )

    assert answer is not None
    system_prompt = captured["body"]["messages"][0]["content"]
    assert "teman kampus RuangKampus yang asik" in system_prompt
    assert "untuk Bahasa Indonesia gunakan gue/lu secara natural" in system_prompt
    assert "untuk English gunakan English yang jelas" in system_prompt
    assert "Target maksimal 80 kata" in system_prompt
    assert "maksimal 3 bullet" in system_prompt
    assert "Pertanyaan sederhana cukup 1-2 kalimat" in system_prompt
    assert "Jangan membuat esai" in system_prompt
    assert "bullet '•'" in system_prompt
    assert "Maksimal satu emoji" in system_prompt
    assert "dataset slang Bahasa Indonesia RuangKampus" in system_prompt
    assert "jangan memamerkan isi leksikon" in system_prompt
    assert "kartu hasil ruangan" in system_prompt
    assert "verified_backend_facts" in system_prompt


def test_rukka_prompt_matches_english_user_language(monkeypatch):
    captured = {}

    def fake_post(url, **kwargs):
        captured["body"] = kwargs["json"]
        return FakeResponse(provider_response(
            "You can compare the two options by checking access, capacity, and the time each group needs."
        ))

    monkeypatch.setattr(httpx, "post", fake_post)
    answer = generate_grounded_assistant_message(
        message="How can I compare two room options for a student club?",
        intent="OUT_OF_SCOPE",
        deterministic_message="I can help think it through.",
        filters={}, rooms=[], alternative_slots=[], follow_up_questions=[],
        availability_checked=False, settings=configured_settings(),
    )

    assert answer.startswith("You can compare")
    system_prompt = captured["body"]["messages"][0]["content"]
    assert "untuk English gunakan English yang jelas" in system_prompt
    assert "tanpa slang Indonesia" in system_prompt


def test_rukka_preserves_paragraph_and_bullet_structure(monkeypatch):
    expected = (
        "Oke, menurutku sistemnya perlu dibuat transparan.\n\n"
        "Pertimbangannya:\n"
        "• Prioritaskan aksesibilitas dan kebutuhan khusus.\n"
        "• Atur durasi supaya kesempatan terbagi merata.\n"
        "• Gunakan aturan yang jelas dan bisa dipantau.\n\n"
        "Intinya, semua mahasiswa harus punya kesempatan yang adil."
    )

    def fake_post(url, **kwargs):
        return FakeResponse(provider_response(expected))

    monkeypatch.setattr(httpx, "post", fake_post)
    answer = generate_grounded_assistant_message(
        message="Gimana sistem peminjaman ruang kampus yang adil?",
        intent="OUT_OF_SCOPE",
        deterministic_message="Aku fokus membantu urusan ruangan kampus.",
        filters={},
        rooms=[],
        alternative_slots=[],
        follow_up_questions=[],
        availability_checked=False,
        settings=configured_settings(),
    )

    assert answer == expected


def test_slang_dataset_hints_are_used_to_understand_not_explained_to_students(monkeypatch):
    captured = {}

    def fake_post(url, **kwargs):
        captured["body"] = kwargs["json"]
        return FakeResponse(provider_response(
            "Nah, sistem yang adil perlu aturan jelas dan kesempatan yang seimbang."
        ))

    monkeypatch.setattr(httpx, "post", fake_post)
    answer = generate_grounded_assistant_message(
        message="Wkwk, gaskeun, gw mager. Menurutmu sistem kampus yang adil gimana?",
        intent="OUT_OF_SCOPE",
        deterministic_message="Aku fokus membantu urusan ruangan kampus.",
        filters={},
        rooms=[],
        alternative_slots=[],
        follow_up_questions=[],
        availability_checked=False,
        settings=configured_settings(),
    )

    assert answer is not None
    payload = json.loads(captured["body"]["messages"][1]["content"])
    hinted_words = {
        item["headword"]
        for item in payload["language_hints"]
    }
    assert {"wkwk", "gaskeun", "mager"}.issubset(hinted_words)
    system_prompt = captured["body"]["messages"][0]["content"]
    assert "gunakan hanya untuk memahami slang" in system_prompt
    assert "jangan memamerkan isi leksikon" in system_prompt
    assert "Target maksimal 80 kata" in system_prompt
    assert "gaskeun" not in answer.lower()
    assert "mager" not in answer.lower()
