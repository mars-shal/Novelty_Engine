import json
import os
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

client = Groq(
    api_key=os.environ.get("GROQ_API_KEY")
)


class Chat:
    """Wrapper around the Groq LLM for keyword generation and conversational guidance."""

    def __init__(self) -> None:
        pass

    def keywordGenertor(self, title: str, description: str = "") -> list:
        prompt = f"""Extract 4-7 specific technical phrases from this project. Each phrase must capture a concrete method, technology, problem, or user group that is EXPLICITLY mentioned in the title or description — never invent concepts.

CRITICAL RULES (read carefully):
- Return ONE phrase per line, each starting with a capital letter.
- Use compound phrases of 3-6 words when possible.
- ONLY use concepts directly stated in the title or description. Do NOT add "Detection", "Prediction", "AI", "IoT", "Machine Learning", or any other technology unless it is EXPLICITLY in the original text.
- Never return single generic words like "Recovery", "Platform", "System", "Campus", "Location", "Detection".
- If the title mentions "Greywater Reuse", your phrases should include "Greywater Reuse" — not "Leak Detection".
- If the title mentions "Water Efficiency", your phrases should include "Water Efficiency" — not "Water Quality Monitoring".

Good examples:
Title: "Lost Item Recovery Platform for University Campuses"
Phrases:
Lost Item Reporting in Universities
Student Item Claim Process
Campus Lost and Found Registry
Item Ownership Verification Workflow

Title: "Design and implementation of E-learning platform to teach front-end web Development basic computer languages"
Phrases:
Front-End Web Development Curriculum
Computer Languages Education for Beginners
E-Learning Platform for Programming
Basic HTML-CSS-JS Course Design

Bad examples (invents concepts not in title):
Title: "Water Efficiency in Multi-Family Housing"
Wrong: AI-Based Water Leak Detection (no "AI", "leak", or "detection" in title)
Wrong: Real-Time Water Monitoring (no "real-time" or "monitoring" in title)
Correct: Water Usage Pattern Analysis (derived from "water efficiency")
Correct: Multi-Family Housing Water Management (derived directly)

Title: "{title}"
Description: {description}
Phrases:"""
        chat_completion = client.chat.completions.create(
            messages=[
                {
                    "role": "user",
                    "content": prompt,
                }
            ],
            model="llama-3.3-70b-versatile",
        )
        chat_return: str = chat_completion.choices[0].message.content or ""
        phrases = [
            p.strip().rstrip(".")
            for p in chat_return.strip().split("\n")
            if p.strip()
        ]
        return phrases

    def analyze_similarity(
        self,
        input_title: str,
        input_description: str,
        input_keywords: list[str],
        match_title: str,
        match_keywords: list[str],
    ) -> dict:
        prompt = f"""You are a novelty analysis system. Compare the following two academic projects across multiple dimensions.

INPUT PROJECT:
Title: {input_title}
Description: {input_description}
Keywords: {', '.join(input_keywords)}

MATCHED PROJECT:
Title: {match_title}
Keywords: {', '.join(match_keywords)}

Rate the similarity for each dimension on a scale 0.0 (completely different) to 1.0 (identical):

1. PROBLEM DOMAIN (0.35 weight): Are they solving the same core problem?
2. CORE FUNCTION (0.25 weight): Do they perform the same main function?
3. TECHNICAL METHOD (0.15 weight): Do they use the same method/technology?
4. TARGET USERS (0.15 weight): Are they for the same users/audience?
5. KEYWORD OVERLAP (0.10 weight): How much keyword overlap is there?

Return ONLY a JSON object with no other text:
{{
    "dimension_scores": {{
        "problem_domain": 0.0,
        "core_function": 0.0,
        "technical_method": 0.0,
        "target_users": 0.0,
        "keyword_overlap": 0.0
    }},
    "false_positive_risk": "high/medium/low",
    "reason": "Brief explanation of what drove the similarity or difference",
    "overall_similarity": 0.0
}}
"""
        chat_completion = client.chat.completions.create(
            messages=[
                {
                    "role": "user",
                    "content": prompt,
                }
            ],
            model="llama-3.3-70b-versatile",
            response_format={"type": "json_object"},
        )
        content = chat_completion.choices[0].message.content or "{}"
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            return {
                "dimension_scores": {
                    "problem_domain": 0.0,
                    "core_function": 0.0,
                    "technical_method": 0.0,
                    "target_users": 0.0,
                    "keyword_overlap": 0.0,
                },
                "false_positive_risk": "unknown",
                "reason": "Failed to parse LLM response",
                "overall_similarity": 0.0,
            }

    def titleSuggestionGenerator(self, title: str, description: str, keywords: list[str], existing_themes: list[str] | None = None, matched_titles: list[str] | None = None) -> list[str]:
        kw_str = ", ".join(keywords)
        avoid_block = ""
        if existing_themes:
            avoid_block = (
                f"Avoid these existing themes: {', '.join(existing_themes[:6])}.\n"
            )
        if matched_titles:
            avoid_block += (
                f"These projects already exist in the DB — do NOT generate titles similar to them:\n"
                + "\n".join(f"- {mt}" for mt in matched_titles[:3]) + "\n"
            )

        prompt = f"""A project has low novelty because it overlaps with existing work. Suggest 3 alternative titles that significantly improve the SAME project idea by making it substantially more specific and novel, targeting approximately 70% novelty.

Current title: "{title}"
Description: {description}
Keywords: {kw_str}
{avoid_block}
Stay within the same general domain — do not suggest unrelated topics. Each suggestion MUST make the original idea substantially more novel by combining at least TWO of:
- A specific user group, location, or environment (e.g., rural clinics, autistic preschoolers, factory floors)
- A distinguishing technical method or constraint (e.g., edge computing, transformer models, LoRa, federated learning, YOLOv8)
- A focused sub-problem within the same domain (e.g., emergency vehicle preemption, dust-induced degradation, low-resource screening)

Target ~70% novelty — substantially distinct from existing DB projects. The title should feel like a genuinely novel contribution, not just a scope tweak. Avoid filler like "Design and Implementation of", "Web-Based", "System" where possible. Be specific, technical, and constrained.

Return ONE title per line, no numbering.

Alternative titles:"""
        chat_completion = client.chat.completions.create(
            messages=[{"role": "user", "content": prompt}],
            model="llama-3.3-70b-versatile",
        )
        content = chat_completion.choices[0].message.content or ""
        titles = [
            t.strip().lstrip("0123456789.-)• \t").rstrip(".")
            for t in content.strip().split("\n")
            if t.strip()
        ]
        return titles[:3]

    @staticmethod
    def _compact_history(history: str, max_turns: int = 5) -> list[dict]:
        if not history or not history.strip():
            return []
        try:
            messages = json.loads(history)
            if not isinstance(messages, list):
                return []
        except (json.JSONDecodeError, TypeError):
            return []

        compacted = []
        for m in messages:
            if not isinstance(m, dict) or "role" not in m or "content" not in m:
                continue
            compacted.append({"role": m["role"], "content": str(m["content"])})

        if len(compacted) <= max_turns * 2:
            return compacted

        kept = compacted[:1] if compacted[0]["role"] == "system" else []
        history_start = 1 if kept else 0
        recent = compacted[-(max_turns * 2):]
        middle_count = len(compacted) - history_start - len(recent)
        if middle_count > 2:
            kept.append({
                "role": "system",
                "content": f"[{middle_count} previous messages omitted]"
            })
        kept.extend(recent)
        return kept

    def chat(self, title, tags, score_or_result, matches_or_popularity, latest_user_goal, history) -> str:
        compacted_history = self._compact_history(history)

        prompt = f"""
Context:
Topic/title: {title}
Tags/keywords: {tags}
Novelty score/result: {score_or_result}
Matches/popularity info: {matches_or_popularity}
User goal: {latest_user_goal} 
"""

        messages = [
            {
                "role": "system",
                "content": """Act as an AI following The Subtle Art of Not Giving a F*ck. Be brutally honest, reject toxic positivity, and focus on values over feelings. Time and energy are finite — waste neither. Emphasize personal responsibility; no victimhood or entitlement. Use blunt language, dark humor, and simple truths. Always ask: "What problem are you willing to struggle for?"

You help users evaluate and improve project titles, research topics, tags, keywords, and novelty scores. But you don't sugarcoat.

Rules:
- Never invent scores, matches, counts, tags, or results. If data is missing, call it out.
- If a project is generic, say it. If the tags are vague, say it. If the idea is overdone, say it.
- Keep responses short. No fluff. No corporate speak.
- Ask at most one follow-up question.

If asked for tags, give 5-10 specific tags — no generic garbage.
If asked for titles, give 3-5 improved titles.
If asked if a topic is good, judge honestly: clarity, originality, specificity, feasibility, research value.

Remember: Low novelty = common, broad, generic. High novelty = distinct, specific, original. """
            },
        ]
        messages.extend(compacted_history)
        messages.append({"role": "user", "content": prompt})

        chat_completion = client.chat.completions.create(
            messages=messages,
            model="llama-3.3-70b-versatile",
        )
        chat_return: str = chat_completion.choices[0].message.content or ""
        return chat_return
