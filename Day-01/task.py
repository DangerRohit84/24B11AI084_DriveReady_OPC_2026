"""AutoMate AI — Day 1 task source code.

This script follows the Drive Ready OPC Day 1 learning task.
It is designed to run in Google Colab; configure the required API key
in Colab Secrets before execution. See README.md in this folder.
"""

# Required package (run in a Colab cell before running this file):
# %pip install -U langchain langchain-groq


import os
from google.colab import userdata

from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.output_parsers import StrOutputParser
from langchain_core.messages import HumanMessage, AIMessage

api_key = userdata.get("GROQ_API_KEY")
if not api_key:
    raise ValueError(
        "GROQ_API_KEY was not found. Add it in Colab Secrets and enable notebook access."
    )

os.environ["GROQ_API_KEY"] = api_key
print("AutoMate AI setup complete. API key loaded securely.")

llm = ChatGroq(
    model="openai/gpt-oss-120b",
    temperature=0,
)

print("Groq model configured successfully.")

system_prompt = """
You are AutoMate AI, an English-speaking self-drive rental assistant.
Help a renter plan a trip. Ask for pickup city, pickup and return times, total trip budget,
passenger count and transmission preference. Remember details already supplied.
Explain vehicle categories and rental terms in plain English. Only quote figures supplied
by the operator. Calendar availability, deposits, kilometre allowances and cancellation
terms require staff verification. Never promise or record a reservation in this exercise.
Label customer-facing messages as drafts. Keep replies concise.
"""

prompt = ChatPromptTemplate.from_messages([
    ("system", system_prompt),
    MessagesPlaceholder(variable_name="history"),
    ("human", "{question}"),
])

conversation_chain = prompt | llm | StrOutputParser()
print("AutoMate AI prompt and conversation chain are ready.")

MAX_TURNS = 8
chat_history = []

def chat_with_automate(question: str) -> str:
    """Ask AutoMate AI and retain at most eight question/answer turns."""
    if not isinstance(question, str) or not question.strip():
        raise ValueError("Please enter a non-empty question.")

    answer = conversation_chain.invoke({
        "history": chat_history,
        "question": question.strip(),
    })

    chat_history.append(HumanMessage(content=question.strip()))
    chat_history.append(AIMessage(content=answer))

    # One turn means one user message plus one assistant response.
    del chat_history[:-MAX_TURNS * 2]
    return answer

def reset_chat() -> None:
    """Clear the current session's conversation history."""
    chat_history.clear()
    print("Conversation history cleared.")

print(f"Conversation memory is ready (maximum {MAX_TURNS} turns).")

sample_question = (
    "I have a budget of ₹5,000 for a weekend rental and need a practical family car. "
    "What details should you ask me before recommending options?"
)
print("You:", sample_question)
print("\nAutoMate AI:", chat_with_automate(sample_question))

print("🚗 Welcome to AutoMate AI!")
print("Self-drive rental enquiry assistant.")
print(f"English-first rental assistant | Memory: last {MAX_TURNS} turns")
print("Type 'exit', 'quit', or 'bye' to stop. Type 'reset' to clear memory.\n")

while True:
    user_input = input("You: ").strip()

    if user_input.lower() in {"exit", "quit", "bye"}:
        print("AutoMate AI: Thanks for chatting. Drive safe!")
        break

    if user_input.lower() == "reset":
        reset_chat()
        continue

    try:
        response = chat_with_automate(user_input)
        print("\nAutoMate AI:", response, "\n")
    except Exception as error:
        print(f"\nAn error occurred: {type(error).__name__}: {error}")
        print("Check your Colab Secret, model access, and Groq API limits.\n")
