from ruangkampus.services.assistant_intent import detect_assistant_intent
from ruangkampus.services.assistant_response import compose_general_fallback, compose_intent_response, is_unavailable_or_private_query


def test_course_schedule_question_is_honest_and_does_not_claim_exam_data():
    message = "Apakah saya bisa mengetahui jadwal mata kuliah saya?"
    detection = detect_assistant_intent(message)
    assert detection.matched_rule == "ACADEMIC_SCHEDULE_LOOKUP"
    answer = compose_general_fallback(message, detection.matched_rule).casefold()
    assert "jadwal kuliah" in answer
    assert "ujian" not in answer
    assert is_unavailable_or_private_query(message, detection.matched_rule)


def test_capability_question_gets_a_direct_faq_answer():
    assert detect_assistant_intent("Kamu bisanya apa?").intent == "FAQ"
    answer = compose_intent_response("FAQ").casefold()
    assert "jadwal mata kuliah" in answer
    assert "pengajuan reservasi" in answer
