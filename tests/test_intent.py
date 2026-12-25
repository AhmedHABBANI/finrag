from finrag.intent import FILING, early_reply, parse_intent, route
from finrag.plan import Plan

COMPANIES = ["3M", "AMD"]


def test_parse_intent_tolerates_formats_and_defaults_to_filing():
    assert parse_intent("about") == "about"
    assert parse_intent("Label: off-topic.") == "off_topic"
    assert parse_intent("greeting (or thanks)") == "greeting"
    assert parse_intent("I don't know") == FILING
    assert parse_intent("") == FILING


def test_a_named_company_keeps_the_question_on_the_filings_path():
    assert route("greeting", Plan(companies=("3M",))) == FILING
    assert route("off_topic", Plan(named_company="McDonald's")) == FILING
    assert route("about", Plan(named_company="Apple")) == "about"
    assert route("greeting", Plan()) == "greeting"


def test_early_reply_answers_small_talk_and_still_asks_for_a_company():
    hello = early_reply("greeting", Plan(), COMPANIES)
    assert hello["chat"] and "2 US companies" in hello["answer"]
    assert early_reply(FILING, Plan(), COMPANIES)["clarify"]
    assert early_reply(FILING, Plan(companies=("3M",)), COMPANIES) is None
    assert early_reply("greeting", Plan(companies=("3M",)), COMPANIES) is None
