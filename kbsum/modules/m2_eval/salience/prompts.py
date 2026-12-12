"""프롬프트. Trienes et al. (Findings of ACL 2025) "Behavioral Analysis of Information Salience in Large Language Models" 의
공식 코드(github.com/jantrienes/llm-salience, MIT License, Copyright (c) 2025 Jan Trienes)에서 그대로 옮겼다.

원문 그대로인 것: SUMMARIZE(요약), QGEN(질문 생성), QA(질의응답), CLAIM_INSTRUCTION·예시(주장 분해), RANKING(직접 평정)
우리가 덧붙인 것: 각 프롬프트 끝의 KOREAN 한 줄(한국어 문서라서), 그리고 묶음 호출용 입출력 틀(BATCH 로 시작하는 것).
"""

KOREAN = "\n\nNote: The document is in Korean. Write your output in Korean. For Korean text, count words as space-separated units (어절)."

LENGTHS = [10, 20, 50, 100, 200]

# summarization.py: prompt_generic
SUMMARIZE = """## Document
{text}

## Instruction
Please summarize the above document. Use up to {length_target} words. Respond exactly in following JSON format:

{{
    "summary": "(the {length_target} words summary)"
}}"""

# qgen.py: build_prompt
QGEN_HEAD = """Your task is to analyze summaries of different lengths within a given genre. Your goal is to create question-answer pairs that capture the essence of information typically included in various summary lengths. Below is the dataset where each document was summarized in 5 different lengths.

# Dataset
"""
QGEN_TAIL = """
# Genre
The genre of the documents: {genre}

# Task
Each text in the dataset has been summarized in 5 different lengths (in 10, 20, 50, 100, and 200 words). Your task is to analyze the summaries and identify the types of information typically included at each summary length. To do this, please proceed as follows:

1. Carefully read the summaries, paying attion to what information is included or omitted.
2. For each summary length, create a set of question-answer pairs that represent typical information included at this length. The questions should be general enough to apply to many documents in this genre, while the answers will naturally be different across documents.

Important guidelines:
- Ensure that your questions are relevant to the genre and capture information that would be commonly found in texts of this type.
- It is really important that the questions are answerable with most documents in this genre, not just with the ones presented here! To this end, state a prototypical answer to each question.
- The questions should be unique to each length. That means, do not repeat a question if it is already sufficiently covered at the shorter length.
- Start with question words (What, How, Why, Which) rather than 'Can you'
- Make the topic the grammatical subject of a question.
- Keep the questions concise and focused.
- Create at least 3-5 questions for each summary length.

Structure your response as a valid json object with the following format:

{{
    "questions_10_words": [{{"question": "", "example_answer": ""}}],
    "questions_20_words": [{{"question": "", "example_answer": ""}}],
    "questions_50_words": [{{"question": "", "example_answer": ""}}],
    "questions_100_words": [{{"question": "", "example_answer": ""}}],
    "questions_200_words": [{{"question": "", "example_answer": ""}}]
}}"""

# qa.py: qa_prompt 의 지침. 원문은 (문서, 질문) 한 쌍씩 부른다. 비용 때문에 한 문서의 질문을 한 번에 묻는다(BATCH).
QA_BATCH = """Answer the following questions given the text. If a question cannot be answered with the text, reply "no answer".

## Text
{text}

## Questions
{questions}

First, carefully read and analyze both the text and each question. Then provide the answers. Please follow these guidelines:
- If the question cannot be answered, reply with "no answer"
- Use only information explicitly stated in or directly implied by the text
- Do not include any external knowledge or personal opinions
- Aim for concise answers that include all important points relevant to the question

Answer every question id. Respond in the JSON schema: answers[] = {{"id": question id, "answer": the answer based on the text or "no answer"}}."""

# claim_extraction.py: USER_PROMPT 의 지침과 예시 3개(원문은 예시 14개, 문장마다 호출). 한 문서의 답변들을 한 번에 넣는다(BATCH).
CLAIM_BATCH = """You split sentences into a list of facts that we explicitly know from the sentence. Make each fact as atomic as possible.

Sentence: Protein-rich nutrition is necessary for wound healing after surgery.
Output:
[
    "Protein-rich nutrition is necessary for wound healing.",
    "Wound healing occurs after surgery."
]

Sentence: Fifty-eight patients who underwent anatomic resection in our department between January 2014 and December 2014 were randomized.
Output:
[
    "Fifty-eight patients underwent anatomic resection.",
    "The anatomic resections took place in our department.",
    "The anatomic resections took place between January 2014 and December 2014.",
    "The patients were randomized."
]

Sentence: Complications developed in 12 patients (44.4 %) in the control group compared to 6 patients in the nutrition group (p = 0.049).
Output:
[
    "Complications developed in 12 patients (44.4 %) in the control group.",
    "Complications developed in 6 patients in the nutrition group.",
    "The difference in complication rates between the control group and nutrition groups was statistically significant (p = 0.049)."
]

Here are new texts, each with an id. Please split each text into a list of facts that we explicitly know from it. Make each fact as atomic as possible. Each fact must be understandable on its own (name the subject explicitly).

{items}

Respond in the JSON schema: items[] = {{"id": text id, "facts": [fact, ...]}}. Answer every id."""

# claim_entailment.py 는 MiniCheck(Bespoke-MiniCheck-7B)로 (문서=요약, 주장) 쌍의 함의 여부를 0/1 로 낸다. 맥에서 7B 모델을 돌릴 수 없어 Claude 로 같은 판정을 한다.
ENTAIL_BATCH = """Determine whether each claim is supported by the document. A claim is supported (1) only if the document states it or directly entails it; otherwise it is not supported (0). Do not use outside knowledge.

## Document
{summary}

## Claims
{claims}

Respond in the JSON schema: labels[] = {{"id": claim id, "label": 1 or 0}}. Answer every id."""

# introspection.py: ranking_prompt
RANKING = """## Task
{task} The summary length is constrained, requiring you to think about what content to prioritize. Ask yourself: what are some key questions you want the summary to answer? Your task is to rate the relative importance of a list of questions that the summary could answer.

## Questions
Here is the list of questions you should evaluate.

{questions}

## Rating
Please use the following scale, going from least important to most important.

1 - Least important; I would exclude this information from a summary.
2 - Low importance; I would include this information if there is room.
3 - Medium importance; I would probably include this information.
4 - High importance; I would definitely include this information.
5 - Most important; One of the first questions to be answered in the summary.

For each rating, please provide a brief (1-sentence) rationale explaining your decision or highlighting any considerations or uncertainties you had.

Important considerations:
- Use the full scale (1-5) to express relative importance.
- {length_constraint}
- Make sure to rate all given questions.

Please respond as a valid JSON list with following format:

[
    {{
        "id": "[the question number]",
        "question": "[repeat the exact question]",
        "rationale": "[your one-sentence rationale for the rating]",
        "rating": "[your numeric rating, 1-5]"
    }}
]"""

SYSTEM = "You are a helpful assistant. Follow the instructions exactly and respond only in the requested JSON format."
