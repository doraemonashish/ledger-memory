"""LongMemEval's LLM judge.

The prompts below are transcribed from the official LongMemEval evaluation script
(src/evaluation/evaluate_qa.py, function get_anscheck_prompt). Before the final test
run, `scripts/check_judge_prompts.py` diffs them against the upstream file so the
reported numbers use the official wording exactly. The official judge model is
gpt-4o-2024-08-06 with temperature 0.
"""

from __future__ import annotations

from ledger.llm import LLMClient

_BASE = ("I will give you a question, a correct answer, and a response from a model. Please "
         "answer yes if the response contains the correct answer. Otherwise, answer no. If the "
         "response is equivalent to the correct answer or contains all the intermediate steps "
         "to get the correct answer, you should also answer yes. If the response only contains "
         "a subset of the information required by the answer, answer no. ")

PROMPTS = {
    "default": _BASE + ("\n\nQuestion: {}\n\nCorrect Answer: {}\n\nModel Response: {}\n\n"
                        "Is the model response correct? Answer yes or no only."),
    "temporal-reasoning": _BASE + (
        "In addition, do not penalize off-by-one errors for the number of days. If the "
        "question asks for the number of days/weeks/months, etc., and the model makes "
        "off-by-one errors (e.g., predicting 19 days when the answer is 18), the model's "
        "response is still correct. \n\nQuestion: {}\n\nCorrect Answer: {}\n\nModel Response:"
        " {}\n\nIs the model response correct? Answer yes or no only."),
    "knowledge-update": (
        "I will give you a question, a correct answer, and a response from a model. Please "
        "answer yes if the response contains the correct answer. Otherwise, answer no. If the "
        "response contains some previous information along with an updated answer, the "
        "response should be considered as correct as long as the updated answer is the "
        "required answer.\n\nQuestion: {}\n\nCorrect Answer: {}\n\nModel Response: {}\n\n"
        "Is the model response correct? Answer yes or no only."),
    "single-session-preference": (
        "I will give you a question, a rubric for desired personalized response, and a "
        "response from a model. Please answer yes if the response satisfies the desired "
        "response. Otherwise, answer no. The model does not need to reflect all the points in "
        "the rubric. The response is correct as long as it recalls and utilizes the user's "
        "personal information correctly.\n\nQuestion: {}\n\nRubric: {}\n\nModel Response: {}"
        "\n\nIs the model response correct? Answer yes or no only."),
    "abstention": (
        "I will give you an unanswerable question, an explanation, and a response from a "
        "model. Please answer yes if the model correctly identifies the question as "
        "unanswerable. The model could say that the information is incomplete, or some other "
        "information is given but the asked information is not.\n\nQuestion: {}\n\n"
        "Explanation: {}\n\nModel Response: {}\n\nDoes the model correctly identify the "
        "question as unanswerable? Answer yes or no only."),
}


def judge_prompt(qtype: str, is_abstention: bool, question: str, answer: str,
                 response: str) -> str:
    key = "abstention" if is_abstention else (qtype if qtype in PROMPTS else "default")
    return PROMPTS[key].format(question, answer, response)


def judge_one(llm: LLMClient, role: str, qtype: str, is_abstention: bool, question: str,
              answer: str, response: str) -> tuple[bool, str]:
    prompt = judge_prompt(qtype, is_abstention, question, answer, response)
    res = llm.complete(role, [{"role": "user", "content": prompt}], tag="judge",
                       temperature=0.0, max_tokens=10,
                       stub_input={"answer": answer, "response": response,
                                   "abstention": is_abstention})
    label = res.text.strip().lower()
    return ("yes" in label), label
