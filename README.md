# AutoMate AI

AutoMate AI is a self-drive rental assistant for a local operator. It checks trip dates against a fleet calendar, quotes available cars and lets the owner approve requests. [Run the rental demo](AutoMate-AI/README.md).

## Daily learning and implementation

This repository also holds the Drive Ready OPC daily submissions. Days 1–7 apply the course exercises to self-drive rentals. The original [dealership prototype](AutoMate-AI/DEALERSHIP.md) and its planning documents are retained for reference.

### Day 1 — LLM chatbot foundation

Required source: `Day-01/task.py`  
Optional Colab notebook: `Day-01/AutoMate_AI_Day_01.ipynb`

Practice LangChain model calls, system instructions, secure API-key use, and conversational memory.

### Day 2 — Prompt engineering and Python foundations

Required source: `Day-02/task.py`  
Optional Colab notebook: `Day-02/AutoMate_AI_Day_02.ipynb`

Practice role/facts/rules/format, few-shot prompting, JSON, dictionaries, type hints, decorators, memory, and error handling.

### Day 3 — First basic LangChain agent

Required source: `Day-03/task.py`  
Test data: `Day-03/test.csv`  
Optional Colab notebook: `Day-03/AutoMate_AI_Day_03.ipynb`

Create the first basic agent, understand brain/instructions/tools/memory and the ReAct loop, and test ten rental-assistant scenarios. This first agent has no external tools yet.

### Day 4 — Rental agent with tools and Google Sheets

Required source: `Day-04/task.py`  
Test prompts: `Day-04/test.csv`  
Implementation guide: `Day-04/README.md`

- Connect a LangChain agent to a rental operator’s Google Sheets workbook.
- Search available vehicle inventory using `search_inventory`.
- Calculate base rental quotes from the daily rate and trip duration.
- Validate customer enquiries with Pydantic and save consented leads using `save_qualified_lead`.
- Handle API rate limits and connection failures.

**Day 4 scope:** Google Sheets inventory lookup and lead logging are included. Customer messaging, vehicle booking, payment, live market data, and vehicle-condition verification are not connected.

### Day 5 — Thread memory and rental-document RAG

Required source: `Day-05/task.py`  
Test prompts: `Day-05/test.csv`  
Implementation guide: `Day-05/README.md`

- Separate conversation histories using LangGraph thread IDs and an in-memory checkpointer.
- Upload authorised rental PDFs, split them into overlapping chunks, and embed them.
- Store and retrieve vectors with Chroma.
- Use RAG to answer from the uploaded documents, cite source pages, and decline unsupported questions.
- Test cross-thread isolation and document-grounded answers.

**Day 5 scope:** the exercise uses `InMemorySaver` and a local Chroma directory for Colab learning. It is not production persistence or a long-term customer-profile store. Upload only non-sensitive business documents you are authorised to use.

### Day 6 — Multi-agent orchestration with LangGraph

Required source: `Day-06/task.py`  
Inventory template: `Day-06/inventory_template.csv`  
Test cases: `Day-06/test.csv`  
Implementation guide: `Day-06/README.md`

- Use structured LLM intent classification to route messages into `inventory`, `faq`, or `other`.
- Connect classifier and specialist nodes with LangGraph conditional edges.
- Pass the message, detected intent, reply, sources, and inventory matches through shared graph state.
- Search locally authorised rental CSV records with deterministic Python filtering.

**Day 6 scope:** a foundational routed graph with one configured LLM and specialist nodes. It is not yet a production multi-agent system. Inventory is a local CSV; FAQ content is sample reference material. No live booking calendar or customer messaging is connected.

### Day 7 — Owner approval for a rental request

[Run the Day 7 exercise](Day-07/README.md) to quote a trip, pause for owner review and save approved requests to CSV.

## Original dealership planning documents

- [Product vision](docs/PRODUCT_VISION.md)
- [Business model](docs/BUSINESS_MODEL.md)
- [System architecture](docs/SYSTEM_ARCHITECTURE.md)
- [Development roadmap](docs/DEVELOPMENT_ROADMAP.md)

## Repository structure

```text
24B11AI084_DriveReady_OPC_2026/
├── Day-01/
│   ├── task.py
│   ├── README.md
│   └── AutoMate_AI_Day_01.ipynb
├── Day-02/
│   ├── task.py
│   ├── README.md
│   └── AutoMate_AI_Day_02.ipynb
├── Day-03/
│   ├── task.py
│   ├── README.md
│   ├── test.csv
│   └── AutoMate_AI_Day_03.ipynb
├── docs/
│   ├── PRODUCT_VISION.md
│   ├── BUSINESS_MODEL.md
│   ├── SYSTEM_ARCHITECTURE.md
│   └── DEVELOPMENT_ROADMAP.md
└── requirements.txt
```

## Run the learning tasks

Run the notebooks in Google Colab or use the `task.py` source files in a compatible environment. The current exercises use:
- Day 1 and Day 2: Groq API via LangChain-Groq; Colab Secret `GROQ_API_KEY`.
- Day 3: Google Gemini or OpenAI; Colab Secret `GOOGLE_API_KEY` or `OPENAI_API_KEY`.

Install the packages listed in `requirements.txt` and any day-specific dependencies. Model identifiers and provider availability can change; check your provider's current model catalogue before running.

## Product principles

1. **Truth over fluency:** never invent vehicle stock, prices, mileage, or condition.
2. **Human approval:** staff approve customer-facing messages and consequential changes.
3. **Traceability:** show the source record and freshness of inventory information.
4. **Least privilege:** connect only to the systems and data required.
5. **Privacy by design:** collect only necessary customer data and define access and retention.
6. **Cost-aware AI:** use ordinary code for calculations, filtering, validation, and scheduled work; use LLMs for language understanding and drafting.
7. **Validate before scaling:** interview dealers and measure a pilot before expanding features.

## Current status

**Stage:** Learning prototypes and product discovery.  
**Live dealership integrations:** None yet.  
**Commercial launch:** Not started.

## Security

Never commit API keys, `.env` files, access tokens, customer personal data, or dealership credentials. Use Colab Secrets or a proper secret manager.
