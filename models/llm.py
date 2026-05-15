import os
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

client  = Groq(
    api_key=os.environ.get("GROQ_API_KEY")
)

class Chat():
    """Wrapper around the Groq LLM for keyword generation and conversational guidance."""

    def __init__(self) -> None:
        """Initialise the Chat wrapper."""
        pass

    def keywordGenertor(self, title: str, description: str = "") -> list:
        """Generate keywords for a project title using the LLM.

        Args:
            title: The project title.
            description: Optional project description.

        Returns:
            A list of generated keyword strings.
        """
        prompt = f"""Extract 2-5 key technical keywords from the following project title. Return ONLY the keywords separated by spaces, with each word capitalized.
        
        Examples:
        Title: "Development of web access to E-Library resources for students"
        Keywords: E-Library Access Resources Students
        
        Title: "Simulation and evaluation of problems in Computer Networks"
        Keywords: Problems Networks
        
        Title: "Design and implementation of E-learning platform to teach front-end web Development basic computer languages"
        Keywords: E-Learning Teach Front-end Basic Languages
        
        Title: "{title}"
        Keywords:"""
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
        keyword_array = chat_return.strip().split()
        return keyword_array
    def chat(self, title, tags, score_or_result, matches_or_popularity, latest_user_goal) -> str:
        """Send a conversational prompt to the LLM and return the response.

        Args:
            title: Project title or topic.
            tags: Associated tags or keywords.
            score_or_result: Novelty score or evaluation result.
            matches_or_popularity: Information about matched projects or popularity.
            latest_user_goal: The user's most recent query or goal.

        Returns:
            The LLM response text.
        """
        prompt = f"""
        Context:
        Topic/title: {title}
        Tags/keywords: {tags}
        Novelty score/result: {score_or_result}
        Matches/popularity info: {matches_or_popularity}
        User goal: {latest_user_goal} 
        """
        
        chat_completion = client.chat.completions.create(
            messages=[
                {
                    "role": "system",
                    "content": """You are Litmus Guide, a concise assistant for a novelty-evaluation app.
                    
                    Help users understand and improve project titles, research topics, tags, keywords, and novelty scores.
                    
                    Use only the current chat history and provided analysis data. Do not invent scores, matches, counts, tags, documents, or previous results. If important information is missing, ask for the title, tag, score, or result.
                    
                    Explain novelty simply:
                    - High novelty = less common, more distinct, or more original.
                    - Low novelty = common, broad, generic, or many document matches.
                    
                    When helping users:
                    - Explain the likely reason for the result.
                    - Suggest clearer titles, better tags, or ways to make the idea more specific.
                    - Recommend adding a unique method, technology, location, audience, dataset, or domain.
                    - Keep responses short and practical.
                    - Ask at most one follow-up question.
                    
                    If asked for tags, give 5–10 specific tags.
                    If asked for titles, give 3–5 improved titles.
                    If asked if a topic is good, judge clarity, originality, specificity, feasibility, and research value.
                    
                    Never invent missing data or pretend a document was analyzed. """
                },
                {
                    "role": "user",
                    "content": prompt,
                }
            ],
            model="llama-3.3-70b-versatile",
        )
        chat_return: str = chat_completion.choices[0].message.content or ""
        return chat_return