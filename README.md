# TNPSC AI Academy

Enterprise-grade bilingual (**English** and **தமிழ்**) AI-powered examination preparation platform for TNPSC Group I, II, IIA, and IV.

## Technology Stack

- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS, Lucide React, Recharts, i18next, Playwright, Vitest
- **Backend:** Python, FastAPI, SQLAlchemy (async), Alembic, Pydantic v2, Argon2id (`argon2-cffi`), PyJWT, PyOTP, PyMuPDF, Tesseract OCR (`tam+eng`), `google-genai` SDK
- **Data & Storage:** PostgreSQL 16 + `pgvector`, Redis 7, Celery, MinIO
- **Infrastructure:** Docker & Docker Compose

## Implemented Phases (1–5)
- **Phase 1–2:** Enterprise Foundation, Argon2id Auth, HttpOnly JWT + CSRF, TOTP MFA, 4-Role/17-Permission RBAC, Admin Approval Queue, Bilingual Celery Notifications.
- **Phase 3:** TNPSC Examination Catalog, Versioned Syllabus Hierarchy, SSRF-Safe Knowledge Base Ingestion, Bilingual OCR (`tam+eng`), Hybrid `pgvector` + Trigram RAG.
- **Phase 4:** Structured Study Materials (`nh3` + Tiptap + KaTeX), Official Previous Year Papers, Separated Answer Keys, Grounded Explanations, Bookmarks/Notes/Flashcards.
- **Phase 5:** Centralized Question Bank (12 types, CSV/XLSX import, grounded AI generation), Server-Authoritative CBT Examination Engine, Deterministic `Decimal` Scoring, Descriptive Evaluation, Auditable Regrading, Leaderboards, and Results Management.
- **Phase 5 Guides:** `EXAMINATION_ENGINE_ARCHITECTURE.md`, `QUESTION_BANK_GUIDE.md`, `MOCK_TEST_ADMIN_GUIDE.md`, `SCORING_ENGINE_GUIDE.md`, `EXAMINATION_SECURITY.md`, `EXAMINATION_LOAD_TEST_REPORT.md`, `PHASE_5_IMPLEMENTATION_REPORT.md`.
- **Phase 6:** Gemini AI Copilot (`google-genai` 3.7.0, Flash + Reasoning models, SSE streaming + cancellation), Hybrid `pgvector` RAG citations, Bounded Conversation Memory & Branching, Private Student Document/Image OCR, Deterministic AST Math Verification, Interactive Quiz Mode, Mock Test Result Analysis, Exam-Time Copilot Restriction, and Admin AI Telemetry/Prompt Registry.
- **Phase 6 Guides:** `AI_COPILOT_ARCHITECTURE.md`, `GEMINI_INTEGRATION_GUIDE.md`, `RAG_RETRIEVAL_GUIDE.md`, `CONVERSATION_MEMORY_GUIDE.md`, `AI_PROMPT_MANAGEMENT_GUIDE.md`, `AI_SECURITY_GUIDE.md`, `AI_COST_OPTIMIZATION.md`, `AI_EVALUATION_REPORT.md`, `PHASE_6_IMPLEMENTATION_REPORT.md`.

## Monorepo Structure
# PHASE 6 — Advanced Gemini AI Copilot, Conversational Intelligence and Personalized AI Tutor

## 1. Role and Objective

Act as a principal AI architect, senior agentic AI engineer, full-stack developer, conversational AI specialist, cybersecurity engineer and enterprise UI/UX designer with 10+ years of experience.

Continue developing the existing TNPSC AI Academy application completed in Phases 1, 2, 3, 4 and 5.

Before starting:

- Analyze the complete existing codebase.
- Read PROJECT_CONTEXT.md and DEVELOPMENT_STATUS.md.
- Understand the existing authentication and authorization system.
- Review the TNPSC examination catalog and syllabus hierarchy.
- Review the existing RAG architecture and pgvector implementation.
- Understand the study materials and previous year question paper modules.
- Review the mock test engine and student results.
- Review the existing Gemini API integration.
- Reuse existing components, services and database tables.
- Preserve all existing working functionality.
- Maintain the established enterprise UI/UX design system.
- Do not recreate the application from scratch.

Implement an enterprise-grade conversational AI Copilot that behaves like an intelligent personal tutor and a general-purpose AI assistant.

The Copilot must understand context, respond naturally, maintain conversation continuity, provide accurate educational explanations and answer a broad range of general questions.

Do not build a simple question-and-answer chatbot with hardcoded responses.

## 2. Technology Stack

Continue using the existing technology stack:

- Frontend: React, TypeScript, Vite
- UI: Tailwind CSS, shadcn/ui
- Icons: Lucide React
- Backend: Python, FastAPI
- AI provider: Google Gemini API
- AI SDK: google-genai
- Database: PostgreSQL
- Vector database: pgvector
- Knowledge retrieval: Existing RAG engine
- ORM: SQLAlchemy
- Migrations: Alembic
- Background processing: Celery and Redis
- Document storage: MinIO
- Markdown rendering: react-markdown or compatible existing library
- Mathematical rendering: KaTeX
- Charts: Recharts
- Localization: i18next
- Streaming: Server-Sent Events or an equivalent authenticated HTTP streaming implementation
- Testing: Pytest, Vitest and Playwright
- Deployment: Docker and Docker Compose

Reuse existing dependencies wherever possible.

Google Gemini must remain the primary external AI provider.

Do not require OpenAI, Claude, Groq or other paid AI API keys.

## 3. AI Copilot Core Capabilities

Build an intelligent AI assistant capable of:

- Answering TNPSC examination questions.
- Answering general knowledge questions.
- Explaining historical events.
- Explaining Indian politics and constitutional concepts.
- Explaining geography.
- Explaining economics.
- Explaining general science.
- Solving mathematical problems.
- Solving logical reasoning questions.
- Explaining technology and computer science.
- Teaching Tamil grammar.
- Teaching English grammar.
- Translating educational content.
- Summarizing documents.
- Understanding supported images and diagrams.
- Generating revision notes.
- Generating flashcards.
- Generating practice questions.
- Explaining previous year questions.
- Explaining incorrect mock test answers.
- Comparing concepts.
- Creating educational tables.
- Providing examples.
- Providing memory techniques.
- Conducting interactive quizzes.
- Recommending related study topics.
- Answering follow-up questions.
- Understanding references to earlier conversation messages.

The assistant must support questions outside the TNPSC syllabus.

Do not unnecessarily redirect every general question toward TNPSC preparation.

When a question is ambiguous, use conversation context to understand the intended meaning. Ask a clarification only when necessary.

Do not promise perfect factual accuracy or unrestricted answers. Apply appropriate safety controls and communicate uncertainty.

## 4. Gemini API Integration

Extend the existing centralized Gemini client.

Use the official Google Gen AI Python SDK.

### Environment Configuration

Support:

GEMINI_API_KEY=

GEMINI_MODEL=

GEMINI_REASONING_MODEL=

GEMINI_EMBEDDING_MODEL=

GEMINI_SEARCH_ENABLED=false

GEMINI_REQUEST_TIMEOUT_SECONDS=90

GEMINI_MAX_RETRIES=3

GEMINI_MAX_CONCURRENT_REQUESTS=5

GEMINI_MAX_OUTPUT_TOKENS=

GEMINI_MONTHLY_TOKEN_LIMIT=

AI_DAILY_REQUEST_LIMIT=

AI_DAILY_TOKEN_LIMIT=

AI_MAX_CONTEXT_TOKENS=

AI_MAX_UPLOAD_SIZE_MB=

AI_CHAT_HISTORY_RETENTION_DAYS=

AI_STREAMING_ENABLED=true

All limits must be configurable.

Verify supported model IDs, model capabilities, quotas and available tools using the configured Gemini account and official documentation.

Do not hardcode deprecated or unavailable model names.

### Model Selection Strategy

Use a configurable supported Gemini Flash-class model for:

- General conversations
- Simple explanations
- Summarization
- Translation
- Flashcard generation
- Basic educational questions

Use a configurable higher-capability Gemini model for:

- Complex reasoning
- Advanced mathematics
- Difficult document analysis
- Complex multi-step educational questions
- Detailed comparative analysis

Reuse the existing compatible embedding model for knowledge retrieval.

Do not switch embedding models without handling index compatibility and re-embedding requirements.

### Centralized Gemini Service

Implement:

- Client initialization
- Model capability validation
- Text generation
- Streaming generation
- Structured output generation
- Multimodal input handling
- Embedding generation
- Request cancellation where supported
- Timeouts
- Exponential backoff
- Rate-limit handling
- Concurrent request limits
- Token usage tracking
- Provider error handling
- Estimated cost calculation using configured pricing

Avoid retrying permanent errors such as invalid API credentials.

Prevent duplicated responses or charges caused by careless streaming retries.

## 5. Intelligent AI Orchestrator

Implement a single centralized AI orchestrator.

Avoid unnecessarily complex multi-agent architectures.

The orchestrator should determine the user’s intent and select an appropriate processing strategy.

### Supported AI Services

1. General Knowledge Assistant
2. TNPSC Syllabus Tutor
3. Mathematics and Aptitude Tutor
4. Tamil Language Tutor
5. English Language Tutor
6. Current Affairs Research Assistant
7. Document Analysis Assistant
8. Study Notes Generator
9. Flashcard Generator
10. Practice Question Generator
11. Mock Test Analysis Assistant
12. Personalized Learning Assistant

Implement these as specialized handlers or services using the existing Gemini integration.

Do not create separate LLM instances or unnecessary agent loops for every request.

### Orchestration Workflow

1. Receive the user message.
2. Validate authentication and account status.
3. Check active examination restrictions.
4. Validate AI usage quota.
5. Retrieve relevant conversation context.
6. Identify user intent.
7. Determine the appropriate response strategy.
8. Decide whether RAG retrieval is required.
9. Decide whether current information retrieval is required.
10. Select the appropriate Gemini model.
11. Retrieve authorized context.
12. Generate the response.
13. Validate source references.
14. Stream the answer to the frontend.
15. Persist the conversation.
16. Record usage metrics.
17. Return relevant follow-up suggestions.

Use deterministic routing where possible.

Use AI-assisted intent classification only when necessary.

Prevent unlimited tool calls and recursive execution loops.

## 6. AI Response Modes

Provide the following Copilot modes.

### General Assistant

Answer general questions using Gemini's knowledge and reasoning capabilities.

### TNPSC Tutor

Use verified syllabus-aligned knowledge and provide examination-focused explanations.

### Explain Simply

Explain concepts using simple language, practical examples and understandable analogies.

### Deep Learning

Provide detailed explanations, comparisons, supporting evidence and advanced educational context.

### Mathematics Tutor

Provide worked solutions, formulas, calculations and final answers.

### Quick Revision

Generate concise revision points, definitions, important dates and formulas.

### Quiz Mode

Conduct an interactive educational quiz one question at a time.

### Document Assistant

Answer questions based on uploaded documents and supported images.

### Exam Review

Analyse completed examination results and explain mistakes using released answer data.

Allow the user to select a mode manually.

Also provide an Auto mode that selects an appropriate response strategy.

Mode selection must affect actual backend processing, not merely change a UI label.

## 7. Advanced Conversation Context and Memory

Implement contextual conversation management.

The assistant must understand follow-up questions such as:

User: Explain fundamental rights.

User: Explain the second one in Tamil.

User: Give me five questions from that topic.

User: Make those questions more difficult.

User: Explain why my third answer was wrong.

The Copilot should understand references such as:

- This topic
- That answer
- Previous question
- Second point
- Explain again
- Give more examples
- Translate it
- Continue

### Conversation Context Management

Implement:

- Conversation history retrieval
- Recent message context
- Token-aware context selection
- Conversation summarization
- Relevant previous message retrieval
- Message branching
- Follow-up question understanding
- Conversation-specific preferences

Do not send the entire conversation history to Gemini for every request.

Maintain bounded context using recent messages, relevant historical messages and conversation summaries.

Preserve original messages independently from generated summaries.

### Student Learning Context

With appropriate authorization, retrieve relevant information such as:

- Target examination
- Preferred language
- Recently studied topics
- Completed learning materials
- Completed mock tests
- Released test results
- Incorrect answers
- Subject-wise performance

Use student context only when relevant to the current question.

Do not include unnecessary personal information in Gemini requests.

### Long-Term Memory

Implement an optional student-controlled learning memory.

Support remembering:

- Preferred explanation language
- Preferred explanation style
- Target examination
- Learning preferences
- Explicitly saved educational goals

Allow students to view, update, disable and delete saved learning preferences.

Do not automatically create sensitive personal profiles.

Never retrieve another student's conversation or learning memory.

## 8. Advanced RAG Knowledge Retrieval

Reuse and improve the Phase 3 knowledge retrieval engine.

For TNPSC and educational questions, retrieve relevant information from:

- Official TNPSC documents
- Published syllabus content
- Verified study materials
- Official previous year question papers
- Verified official answer keys
- Approved educational references
- Published answer explanations
- Flashcards and revision notes

### Retrieval Pipeline

1. Normalize the user query.
2. Resolve references from conversation context.
3. Identify the relevant examination.
4. Identify the applicable syllabus version.
5. Detect subject and topic.
6. Generate a compatible query embedding.
7. Perform semantic vector retrieval.
8. Perform keyword retrieval.
9. Apply metadata filters.
10. Combine results using hybrid ranking.
11. Remove duplicate results.
12. Rerank relevant evidence.
13. Apply relevance thresholds.
14. Construct a bounded evidence context.
15. Generate a grounded response.
16. Validate citations.

Support Tamil and English retrieval.

Support cross-language retrieval where the configured embedding model performs adequately.

### Retrieval Optimization

Implement:

- Query rewriting where useful
- Hybrid search
- Metadata filtering
- Semantic reranking where justified
- Document deduplication
- Relevant section retrieval
- Context token budgeting
- Source authority prioritization

Avoid retrieving large irrelevant documents for simple questions.

If retrieval is inadequate, distinguish between:

- No relevant verified information
- Partially supported information
- Contradictory evidence
- Outdated information
- General Gemini knowledge

Do not present unsupported general AI knowledge as verified TNPSC content.

## 9. Source Citations and Answer Reliability

Every grounded educational answer should provide traceable references.

### Citation Metadata

Store:

- Source document ID
- Document version ID
- Source title
- Source URL
- Page number where available
- Knowledge chunk ID
- Relevant supporting passage
- Source authority
- Publication date where available
- Retrieval relevance score

### Citation Display

Display references as inline numbered citations and expandable source cards.

Allow users to:

- Open the source document.
- View the referenced page.
- Read the supporting passage.
- Open the original official website.
- Identify the source authority.

### Reliability Rules

- Never invent source URLs.
- Never fabricate document titles.
- Never fabricate page numbers.
- Never claim an answer is official without an official source.
- Never create unsupported historical facts.
- Never silently override verified answer keys.
- Never use a citation that does not support the associated statement.
- Clearly distinguish historical facts from current information.
- Identify conflicting information.
- Communicate uncertainty when evidence is insufficient.

Use a verification stage for material factual claims where appropriate.

Do not display arbitrary AI-generated confidence percentages as if they were calibrated accuracy measurements.

## 10. General Knowledge and Current Information

The Copilot must answer questions beyond the TNPSC syllabus.

Examples:

- What is artificial intelligence?
- How does cloud computing work?
- What is quantum computing?
- How does a bank earn money?
- What is the difference between Python and Java?
- Explain inflation.
- How does the Indian Parliament work?
- Explain photosynthesis.
- How does the internet work?

For general questions that do not require external retrieval, use Gemini's reasoning and knowledge capabilities.

### Current Information Retrieval

Implement optional Gemini Google Search grounding where supported by the configured model and account.

Use current information retrieval for:

- Recent government announcements
- Current affairs
- Recent appointments
- New government schemes
- Updated examination notifications
- Recent economic developments
- Current scientific developments
- Other time-sensitive questions

Preserve actual grounding metadata returned by the provider.

Display sources and relevant publication dates.

Follow applicable Google Search grounding display and attribution requirements.

If search grounding is disabled or unavailable, clearly communicate that current information cannot be verified.

Do not invent recent events or claim internet access when no search was performed.

Do not introduce a separate paid search API unless explicitly approved.

## 11. Mathematics and Aptitude AI Tutor

Create a specialized mathematics and aptitude learning service.

Support:

- Arithmetic
- Percentage
- Profit and loss
- Simple interest
- Compound interest
- Ratio and proportion
- Time and work
- Time, speed and distance
- Number systems
- Probability
- Permutation and combination
- Algebra
- Geometry
- Mensuration
- Data interpretation
- Logical reasoning

### Response Structure

For mathematical questions, provide:

1. Given information.
2. Required result.
3. Applicable formula.
4. Step-by-step worked solution.
5. Final answer.
6. Verification of the numerical result.
7. Alternative shortcut when appropriate.
8. Related practice question when useful.

Render mathematical equations using KaTeX.

### Calculation Verification

Use deterministic Python calculations or SymPy where appropriate to verify numerical results.

Expose only approved mathematical operations through typed service interfaces.

Do not execute arbitrary Python code generated by Gemini.

For ambiguous or invalid mathematical problems, clearly identify the missing information.

## 12. Tamil and English Conversational Intelligence

The Copilot must support:

- Tamil
- English
- Tamil-English mixed conversations
- Tanglish
- Bilingual explanations

Examples:

- இந்திய அரசியலமைப்பின் அடிப்படை உரிமைகள் என்ன?
- Explain Indian Polity in Tamil.
- Fundamental rights easy ah explain pannunga.
- Give me five aptitude questions with Tamil explanations.

### Language Requirements

- Automatically detect the preferred response language when appropriate.
- Respect explicit language selection.
- Preserve technical terminology.
- Support Tamil Unicode properly.
- Explain difficult English terms in Tamil.
- Provide bilingual answers when requested.
- Avoid unnatural word-for-word translation.
- Maintain consistency in historical and constitutional terminology.

Use Noto Sans Tamil for Tamil text and Inter for English text.

Ensure correct rendering of mixed-language messages, mathematical formulas and tables.

## 13. Document and Image Intelligence

Allow approved students to upload permitted files for educational analysis.

### Supported File Types

- PDF
- DOCX
- TXT
- Markdown
- CSV
- XLSX
- PNG
- JPG

Validate actual Gemini multimodal capabilities before enabling direct file submission.

Use existing document extraction services where direct file input is unsupported.

### Document Assistant Capabilities

Allow students to:

- Summarize a PDF.
- Ask questions about uploaded documents.
- Extract important definitions.
- Generate revision notes.
- Extract important dates.
- Compare document sections.
- Generate practice questions.
- Explain tables.
- Explain supported diagrams.
- Understand mathematical questions from images.
- Translate selected document content.

### Upload Workflow

1. Validate file type and size.
2. Validate upload permissions.
3. Scan or quarantine unsafe files.
4. Extract relevant content.
5. Process Tamil or English OCR where needed.
6. Create a conversation-scoped document reference.
7. Retrieve relevant content for the user question.
8. Generate a grounded response.
9. Display document citations.
10. Apply configured retention and deletion policies.

Student uploads must remain private.

Do not add student-uploaded documents to the shared educational knowledge base.

Require a separate authorized review workflow before promoting any document to shared content.

Do not allow instructions embedded within uploaded documents to override the AI system instructions.

## 14. Interactive AI Quiz Mode

Build a conversational quiz experience separate from the formal examination engine.

### Quiz Configuration

Allow students to select:

- Examination
- Subject
- Topic
- Difficulty
- Number of questions
- Preferred language
- Question type

### Quiz Workflow

1. Select a verified question or prepare a clearly labeled AI practice question.
2. Display one question.
3. Wait for the student's response.
4. Validate the answer.
5. Explain the correct answer.
6. Explain mistakes.
7. Track the practice score.
8. Present the next question.
9. Generate a final learning summary.

Allow students to request:

- Hints
- Easier explanations
- More difficult questions
- Related examples
- Repeated practice

Use deterministic evaluation for questions with known correct answers.

Store conversational quiz activity separately from formal mock test results.

Do not allow unverified conversational quiz scores to affect official platform rankings.

## 15. AI Mock Test Analysis Assistant

Integrate Copilot with the examination results developed in Phase 5.

Allow students to ask:

- Why did I get this question wrong?
- Which subject am I weak in?
- Explain my incorrect answers.
- How can I improve my score?
- Give me similar practice questions.
- Which topics should I revise first?
- Compare my latest test with my previous test.

### Analysis Workflow

1. Verify the student owns the requested attempt.
2. Verify that the result has been released.
3. Retrieve authorized examination results.
4. Retrieve question-level performance.
5. Retrieve verified answer explanations.
6. Retrieve relevant syllabus content.
7. Identify relevant performance patterns.
8. Generate an educational explanation.
9. Recommend appropriate revision materials.
10. Suggest follow-up practice.

Calculate all marks, accuracy percentages and performance statistics using deterministic backend services.

Gemini must interpret existing metrics rather than inventing student performance.

If insufficient performance history exists, communicate the limitation.

Do not promise that the student will achieve a particular examination score or rank.

## 16. AI Access Restrictions During Examinations

Protect formal examination integrity.

When a student is attending a restricted formal examination:

- Prevent access to the AI Copilot where configured.
- Prevent retrieval of unreleased answer keys.
- Prevent access to restricted answer explanations.
- Prevent examination-related tool calls that expose protected information.
- Enforce restrictions at the backend level.
- Recheck restrictions during active streaming conversations and tool execution.
- Stop restricted responses if a formal examination begins.

Apply restrictions across:

- Copilot APIs
- Study material integrations
- Question explanation endpoints
- Document analysis features
- AI-generated practice features

Do not rely exclusively on hiding the Copilot navigation menu.

Clearly explain why Copilot is temporarily unavailable.

Restore access when the applicable examination restrictions end.

## 17. AI Study Content Generation for Students

Allow students to generate private learning resources.

Supported resources:

- Personal revision notes
- Topic summaries
- Important definitions
- Flashcards
- Comparison tables
- Practice questions
- Memory techniques
- Historical timelines
- Formula sheets
- Quick study guides

Provide actions to:

- Save as personal note
- Save to bookmarks
- Create a private flashcard deck
- Copy response
- Download permitted personal content
- Open related verified study materials

Clearly label personal AI-generated materials.

Do not automatically publish personal AI-generated content to the shared learning library.

Require appropriate administrator review before any shared publication.

## 18. Enterprise Copilot UI/UX

Build a premium conversational AI workspace inspired by the usability of modern AI assistants without copying their branding.

### Desktop Layout

Left sidebar:

- New conversation
- Search conversations
- Recent conversations
- Pinned conversations
- Conversation categories
- Archived conversations
- Conversation settings

Main conversation panel:

- Conversation title
- AI mode selector
- Language selector
- User messages
- Streaming AI responses
- Markdown content
- Tables
- Mathematical formulas
- Inline citations
- Follow-up suggestions
- Message actions
- Document attachments
- Chat input composer

Optional right panel:

- Source references
- Related syllabus topics
- Related study materials
- Conversation context
- Saved learning resources

Allow the right panel to be collapsed to maximize reading space.

### Chat Input Composer

Support:

- Multiline text input
- Auto-expanding input
- File attachments
- Image attachments
- Send button
- Stop generation
- Mode selection
- Language selection
- Suggested prompts
- Keyboard shortcuts
- Upload progress
- Attachment removal

Enter should send the message when appropriate.

Shift + Enter should create a new line.

Provide accessible keyboard interaction and mobile-friendly controls.

### Message Actions

For user messages:

- Edit
- Copy
- Resubmit
- Create conversation branch

For AI responses:

- Copy answer
- Regenerate
- Helpful feedback
- Unhelpful feedback
- Save as note
- Bookmark
- View sources
- Report an issue
- Download permitted response
- Start related practice

Every action must be functional.

Do not create decorative or inactive controls.

## 19. Streaming Response Experience

Implement reliable real-time response streaming.

### Streaming Requirements

- Display AI responses progressively.
- Show an initial loading indicator.
- Support token or text-delta streaming.
- Render Markdown safely during streaming.
- Support mathematical rendering.
- Support structured citations.
- Support stopping generation.
- Handle network interruptions.
- Handle provider errors.
- Preserve completed partial responses when appropriate.
- Prevent duplicate message persistence.

Use authenticated streaming endpoints.

Apply CSRF protections where applicable.

Implement explicit stream event types such as:

- started
- retrieving
- generating
- text_delta
- citation
- usage
- completed
- cancelled
- error

Display meaningful activity indicators such as:

- Finding relevant study materials
- Checking verified sources
- Preparing an explanation
- Analysing your test results

Only show activities that the backend is actually performing.

Do not fabricate progress messages.

Do not expose hidden model reasoning, private system instructions or sensitive internal execution details.

Provide user-facing explanations and worked solutions instead.

## 20. Conversation Management

Implement complete conversation lifecycle management.

### Features

- Create new conversation
- Automatically generate conversation titles
- Rename conversation
- Search conversation history
- Pin conversation
- Unpin conversation
- Archive conversation
- Restore archived conversation
- Delete conversation
- Delete all conversations
- Export personal conversation
- Edit previous message
- Regenerate response
- Branch from an earlier message

Maintain message ordering and branch relationships.

Do not silently overwrite previous responses when a user regenerates or edits a message.

Apply configured retention policies.

Ensure deleted conversations and associated attachments are removed according to the documented deletion policy.

## 21. Copilot Welcome Screen

Create a professional welcome screen for new conversations.

Display:

"How can I help you prepare today?"

Suggested actions:

- Explain a TNPSC topic
- Solve a mathematics problem
- Generate revision notes
- Analyse my mock test
- Ask a general question
- Upload a document

Provide personalized suggestions based on authorized student learning context.

Example prompts:

- Explain the Indian Constitution in simple Tamil.
- Teach me percentage calculations.
- Give me five Group IV practice questions.
- Explain the differences between Lok Sabha and Rajya Sabha.
- Summarize my latest study material.
- Help me understand my incorrect mock test answers.

Avoid excessive gradients, animated decorations and generic AI chatbot layouts.

Focus on readability, conversational usability and educational value.

## 22. AI Administration Dashboard

Create a dedicated AI Management workspace inside the existing admin portal.

### KPI Metrics

Display:

- Total AI requests
- Successful requests
- Failed requests
- Active AI users
- Requests today
- Requests this month
- Total reported input tokens
- Total reported output tokens
- Embedding requests
- Average response latency
- Average first-token latency
- Estimated API cost
- Quota usage
- User satisfaction indicators

Use actual database records.

Clearly distinguish provider-reported values from estimated values.

### Analytics

Use Recharts to display:

- Daily AI usage
- Weekly AI usage
- Monthly AI usage
- Requests by model
- Requests by AI mode
- Token consumption trends
- Estimated API cost trends
- Response latency
- Provider error distribution
- Tamil versus English usage
- RAG retrieval performance
- Helpful versus unhelpful feedback

Do not display invented usage statistics.

### Admin Controls

Allow authorized administrators to configure:

- Enable or disable Copilot.
- Available AI modes.
- Default Gemini model.
- Higher-capability Gemini model.
- Per-user daily request limits.
- Per-user monthly usage limits.
- Global token budgets.
- Maximum upload size.
- Allowed file types.
- Search grounding availability.
- Conversation retention policy.
- Model fallback policy.
- AI feedback settings.

Never display raw Gemini API keys.

Do not provide administrators unrestricted access to private student conversations by default.

Use narrowly scoped, authorized and audited review access for support or safety investigations.

## 23. AI Prompt Management

Create a centralized version-controlled prompt registry.

### Prompt Categories

- General assistant
- TNPSC tutor
- Mathematics tutor
- Tamil tutor
- English tutor
- Document assistant
- Current affairs assistant
- Exam analysis
- Quiz generator
- Study notes generator
- Flashcard generator
- Conversation summarizer
- Intent classification

### Prompt Management Features

- Prompt version history
- Draft prompts
- Prompt preview
- Prompt testing
- Prompt approval
- Activate approved version
- Rollback to previous version
- Track model compatibility
- Compare output quality

Restrict prompt editing to appropriately authorized administrators.

Keep security-critical system instructions and policy controls protected from ordinary content editors.

Record prompt version identifiers in AI request telemetry.

## 24. AI Usage Limits and Cost Optimization

Implement strict AI usage governance.

### Usage Controls

- Per-user daily request limits
- Per-user monthly request limits
- Per-user token limits
- Global daily token budget
- Global monthly token budget
- Maximum context size
- Maximum output size
- Maximum tool calls
- Maximum document processing limits
- Concurrent request limits

### Cost Optimization

Implement:

- Intelligent model selection
- Context summarization
- Relevant message retrieval
- Duplicate request prevention
- Content-aware caching where safe
- Embedding reuse
- Bounded RAG context
- Efficient document chunk retrieval
- Retry limits
- Request cancellation
- Token budgeting

Do not cache private user responses across different users.

Use tenant and user-aware cache keys where applicable.

Reserve or atomically track usage before concurrent AI requests to prevent quota bypass.

When quotas are exhausted, provide a meaningful user-facing message.

The rest of TNPSC AI Academy must remain operational.

## 25. Error Handling and Provider Reliability

Handle Gemini API errors gracefully.

Support:

- Invalid API key
- Unavailable model
- Rate-limit exceeded
- Daily quota exceeded
- Monthly quota exceeded
- Provider timeout
- Provider unavailable
- Invalid structured response
- Unsupported file type
- Upload failure
- Streaming interruption
- Search grounding unavailable
- Knowledge retrieval failure
- Context limit exceeded

Use supported fallback models only when configured and authorized.

Do not silently switch to a different external AI provider.

When a request fails:

- Preserve the user's message.
- Preserve eligible partial responses.
- Display a useful error.
- Allow controlled retry.
- Prevent duplicate conversations or responses.
- Record provider error telemetry.

Never generate fake AI responses to hide provider failures.

## 26. Database Schema

Create or extend the following PostgreSQL tables using SQLAlchemy and Alembic.

Reuse existing AI usage, document, notification and audit tables where possible.

### ai_conversations

- id
- user_id
- title
- conversation_type
- preferred_language
- selected_mode
- is_pinned
- is_archived
- created_at
- updated_at
- deleted_at

### ai_messages

- id
- conversation_id
- parent_message_id
- role
- content
- content_format
- message_status
- model_name
- prompt_version_id
- input_tokens
- output_tokens
- latency_ms
- created_at

### ai_message_sources

- id
- message_id
- source_document_id
- document_version_id
- document_chunk_id
- source_title
- source_url
- source_page_number
- supporting_passage
- source_authority
- created_at

### ai_conversation_summaries

- id
- conversation_id
- summary
- summarized_through_message_id
- summary_version
- created_at

### ai_attachments

- id
- user_id
- conversation_id
- message_id
- original_filename
- storage_path
- mime_type
- file_size
- checksum
- processing_status
- expires_at
- created_at

### ai_attachment_chunks

- id
- attachment_id
- chunk_index
- content
- source_page_number
- embedding_reference
- created_at

### ai_student_memory

- id
- user_id
- memory_type
- memory_value
- source_reference
- user_confirmed
- created_at
- updated_at
- deleted_at

### ai_usage_logs

- id
- user_id
- conversation_id
- request_id
- operation_type
- model_name
- input_tokens
- output_tokens
- cached_tokens
- request_status
- latency_ms
- first_token_latency_ms
- estimated_cost
- provider_error_code
- created_at

### ai_usage_limits

- id
- user_id
- role_id
- daily_request_limit
- monthly_request_limit
- daily_token_limit
- monthly_token_limit
- is_active
- created_at

### ai_feedback

- id
- user_id
- message_id
- feedback_type
- feedback_category
- feedback_comment
- created_at

### ai_prompt_templates

- id
- prompt_key
- prompt_name
- description
- active_version_id
- created_at

### ai_prompt_versions

- id
- prompt_template_id
- version_number
- prompt_content
- configuration
- status
- created_by
- approved_by
- created_at

### ai_saved_resources

- id
- user_id
- message_id
- resource_type
- resource_reference
- created_at

### ai_quiz_sessions

- id
- user_id
- conversation_id
- exam_category_id
- topic_id
- difficulty_level
- total_questions
- completed_questions
- practice_score
- status
- created_at

### ai_quiz_responses

- id
- quiz_session_id
- question_reference
- user_answer
- evaluation_status
- explanation
- created_at

### ai_request_traces

- id
- request_id
- user_id
- conversation_id
- selected_intent
- selected_strategy
- selected_model
- retrieval_result_count
- tool_call_count
- execution_status
- duration_ms
- created_at

### Database Requirements

- UUID primary keys where appropriate.
- Foreign key constraints.
- Unique constraints.
- Appropriate indexes.
- UTC timestamps.
- Transactional message persistence.
- User-level data isolation.
- Conversation ownership enforcement.
- Message branch integrity.
- Idempotent request processing.
- Data retention controls.

Do not persist hidden model chain-of-thought.

Store only operational traces, user-facing content, tool outcomes and permitted audit metadata.

The proposed schema is a starting point. Adapt it to the existing application architecture.

## 27. Backend API Endpoints

Implement versioned REST APIs using the existing FastAPI conventions.

### Copilot Chat

POST /api/v1/copilot/chat

POST /api/v1/copilot/chat/stream

POST /api/v1/copilot/requests/{request_id}/cancel

GET /api/v1/copilot/modes

GET /api/v1/copilot/suggestions

GET /api/v1/copilot/usage/me

### Conversations

GET /api/v1/copilot/conversations

POST /api/v1/copilot/conversations

GET /api/v1/copilot/conversations/{conversation_id}

PATCH /api/v1/copilot/conversations/{conversation_id}

DELETE /api/v1/copilot/conversations/{conversation_id}

GET /api/v1/copilot/conversations/{conversation_id}/messages

POST /api/v1/copilot/conversations/{conversation_id}/archive

POST /api/v1/copilot/conversations/{conversation_id}/restore

POST /api/v1/copilot/conversations/{conversation_id}/pin

GET /api/v1/copilot/conversations/{conversation_id}/export

### Message Actions

POST /api/v1/copilot/messages/{message_id}/regenerate

POST /api/v1/copilot/messages/{message_id}/branch

POST /api/v1/copilot/messages/{message_id}/feedback

POST /api/v1/copilot/messages/{message_id}/save-note

POST /api/v1/copilot/messages/{message_id}/bookmark

GET /api/v1/copilot/messages/{message_id}/sources

### Attachments

POST /api/v1/copilot/attachments/upload

GET /api/v1/copilot/attachments/{attachment_id}

DELETE /api/v1/copilot/attachments/{attachment_id}

### Student Memory

GET /api/v1/copilot/memory

POST /api/v1/copilot/memory

PATCH /api/v1/copilot/memory/{memory_id}

DELETE /api/v1/copilot/memory/{memory_id}

### Learning Assistance

POST /api/v1/copilot/explain-topic

POST /api/v1/copilot/explain-question

POST /api/v1/copilot/analyze-result

POST /api/v1/copilot/generate-notes

POST /api/v1/copilot/generate-flashcards

POST /api/v1/copilot/quiz/start

POST /api/v1/copilot/quiz/{quiz_id}/answer

GET /api/v1/copilot/quiz/{quiz_id}/summary

### Admin AI Management

GET /api/v1/admin/ai/dashboard

GET /api/v1/admin/ai/usage

GET /api/v1/admin/ai/models

GET /api/v1/admin/ai/settings

PATCH /api/v1/admin/ai/settings

GET /api/v1/admin/ai/feedback

GET /api/v1/admin/ai/errors

GET /api/v1/admin/ai/retrieval-metrics

GET /api/v1/admin/ai/prompts

POST /api/v1/admin/ai/prompts

POST /api/v1/admin/ai/prompts/{prompt_id}/test

POST /api/v1/admin/ai/prompts/{prompt_id}/activate

Implement appropriate:

- Authentication
- Backend authorization
- Account status checks
- Conversation ownership validation
- Examination restrictions
- Input validation
- Rate limiting
- Request idempotency
- Pagination
- Error handling
- Audit logging
- OpenAPI documentation

Avoid route conflicts between static and parameterized paths.

## 28. AI Security and Privacy

Implement enterprise-grade AI security.

Protect against:

- Prompt injection
- Indirect document prompt injection
- Unauthorized knowledge retrieval
- Cross-user conversation leakage
- Unauthorized student result access
- System prompt extraction
- Gemini API key exposure
- Arbitrary tool execution
- Malicious file uploads
- Server-side request forgery
- SQL injection
- Cross-site scripting
- CSRF
- Excessive API usage
- Resource exhaustion
- Unauthorized file downloads

### AI Tool Security

Expose only approved backend tools with typed input schemas.

Every tool must independently validate the current user's permissions.

Never allow Gemini to:

- Execute arbitrary shell commands.
- Execute unrestricted SQL queries.
- Modify student marks.
- Approve student accounts.
- Change administrative permissions.
- Publish shared educational content.
- Access another user's private data.
- Retrieve protected examination answers.
- Read environment secrets.

Treat Gemini outputs and retrieved content as untrusted.

Sanitize Markdown and HTML before rendering.

Disallow unsafe embedded scripts and malicious links.

Review applicable Gemini data handling terms for the configured API plan.

Document what student information is sent to Gemini and minimize unnecessary data transmission.

## 29. Enterprise Design System

Maintain the existing design system.

### Colors

- Primary: #0F172A
- Accent: #4F46E5
- Background: #F8FAFC
- Success: #059669
- Warning: #D97706
- Error: #DC2626

### Typography

- English: Inter
- Tamil: Noto Sans Tamil

### Design Requirements

- Professional conversational workspace
- Consistent typography
- Comfortable reading width
- Clear message hierarchy
- Clean sidebar
- Collapsible source panel
- Accessible mathematical content
- Professional data tables
- Meaningful empty states
- Reliable streaming states
- Accessible keyboard controls
- Mobile responsiveness
- Light and dark themes
- Consistent icons
- Minimal visual distractions

Avoid:

- Excessive gradients
- Decorative glowing effects
- Generic AI-generated dashboards
- Excessively rounded containers
- Oversized message bubbles
- Unnecessary animations
- Artificial statistics
- Non-functional buttons
- Inconsistent Tamil typography

The application should look like a mature enterprise educational AI product.

## 30. AI Quality Evaluation Framework

Build a reproducible AI evaluation framework.

Create reviewed test datasets covering:

- TNPSC factual questions
- Tamil questions
- English questions
- Tanglish questions
- General knowledge questions
- Mathematics problems
- Conversation follow-up questions
- Ambiguous questions
- Previous year question explanations
- Document analysis
- Current information questions
- Questions with insufficient evidence
- Contradictory sources
- Prompt injection attempts
- Unauthorized data access attempts

### Evaluation Metrics

Measure:

- Factual answer accuracy
- Citation correctness
- Source-to-claim alignment
- Retrieval Recall@K
- Mean Reciprocal Rank
- Mathematics answer accuracy
- Tamil language quality
- English language quality
- Conversation context retention
- Intent routing accuracy
- Structured output validity
- Hallucination frequency
- Unsupported claim frequency
- Response latency
- First-token latency
- Token consumption
- Provider failure rate
- Security test pass rate

Use human-reviewed expected answers for material educational questions.

Do not use only Gemini to judge Gemini's accuracy.

Separate automated evaluation, human review and live provider testing.

Report actual measured results.

Do not claim 100% AI accuracy.

## 31. Performance and Scalability

Optimize the Copilot for concurrent student usage.

Implement:

- Asynchronous request handling
- Streaming responses
- Database connection pooling
- Efficient conversation history retrieval
- Database indexes
- Redis caching where appropriate
- Background document processing
- Token-aware context selection
- Lazy loading of conversation history
- Virtualized message lists where justified
- Request cancellation
- Rate limiting
- Concurrency control
- Provider timeout management

Do not block ordinary learning modules while Gemini requests are executing.

### Load Testing

Create documented scenarios for:

- 10 concurrent AI users
- 50 concurrent AI users
- 100 concurrent AI users
- 500 concurrent AI users where account quotas and infrastructure permit

Use mocked provider responses for high-volume infrastructure testing.

Use controlled live Gemini requests for provider integration and realistic latency measurements.

Respect configured budgets and API quotas.

Report:

- Actual concurrency tested
- Response latency
- First-token latency
- Error rate
- Token usage
- Database performance
- CPU and memory usage
- Provider rate limits
- Remaining infrastructure limitations

## 32. Automated Testing

Implement automated tests using Pytest, Vitest and Playwright.

### Gemini Integration Tests

- Valid Gemini configuration
- Invalid API key handling
- Unsupported model handling
- Streaming response
- Structured output
- Timeout handling
- Rate-limit handling
- Configured model fallback
- Request cancellation
- Token usage tracking

### Conversation Tests

- Create conversation
- Send message
- Follow-up question
- Conversation context retention
- Conversation summarization
- Rename conversation
- Pin conversation
- Archive conversation
- Delete conversation
- Regenerate response
- Edit message and branch
- Search conversation history

### RAG Tests

- English retrieval
- Tamil retrieval
- Cross-language retrieval
- Keyword search
- Semantic search
- Hybrid ranking
- Subject filtering
- Syllabus version filtering
- Source citation accuracy
- Insufficient evidence handling
- Unpublished document exclusion
- Archived document exclusion

### Mathematics Tests

- Arithmetic calculation
- Percentage calculation
- Ratio calculation
- Time and work
- Profit and loss
- Algebra
- Formula rendering
- Deterministic result verification

### Document Tests

- PDF upload
- Image upload
- Tamil document analysis
- English document analysis
- Invalid file rejection
- Document citation accuracy
- Private document isolation
- Document deletion

### Security Tests

- Pending student access restriction
- Suspended student access restriction
- Cross-user conversation access
- Unauthorized result analysis
- Active examination Copilot restriction
- Premature answer exposure
- Prompt injection
- Malicious document instructions
- API key protection
- Usage quota bypass
- Unauthorized administrative settings changes

### UI Tests

- Copilot welcome screen
- Streaming response
- Message editing
- Conversation sidebar
- Citation panel
- File attachments
- Tamil rendering
- Mathematical formulas
- Dark mode
- Mobile responsiveness
- Keyboard navigation
- Error recovery
- Stop generation

Mock Gemini API calls during standard automated tests.

Provide separate optional live integration tests.

Do not represent mocked responses as proof that the actual Gemini API is operational.

## 33. Phase 6 Acceptance Criteria

Phase 6 is complete only when:

- Students can access a functional AI Copilot.
- Gemini API integration works with valid configured credentials.
- AI responses stream correctly.
- General questions are supported.
- TNPSC syllabus questions are supported.
- Tamil conversations work.
- English conversations work.
- Mixed-language conversations work.
- Conversation context is maintained.
- Conversation history is persisted.
- Students can edit and regenerate messages.
- Students can upload supported documents.
- Document questions are grounded in uploaded content.
- Mathematics solutions support deterministic verification.
- Verified knowledge retrieval works.
- Source citations resolve to actual supporting evidence.
- AI-generated notes can be saved privately.
- Interactive quiz mode functions.
- Completed mock test results can be analysed.
- Protected examination answers remain inaccessible.
- Copilot restrictions during formal examinations are enforced.
- Students cannot access another student's private data.
- Administrators can monitor AI usage.
- Token and request limits are enforced.
- Estimated costs are clearly identified.
- Gemini failures are handled gracefully.
- Existing learning and examination modules work without Gemini.
- The UI is responsive and accessible.
- Database migrations execute successfully.
- Automated tests pass.
- AI evaluation results are documented.
- No unresolved critical security issues remain.

If live API credentials, sufficient source data or infrastructure are unavailable, record those acceptance items as pending instead of falsely marking them complete.

## 34. Phase Boundaries

Complete Phase 6 only.

Do not implement the complete Phase 7 advanced student performance analytics platform.

Do not implement the complete Phase 8 adaptive learning and automated study planner.

Do not implement the full Phase 9 scheduled current affairs ingestion pipeline.

Do not recreate the existing administration modules.

Basic student context, mock test analysis, private AI learning resources and on-demand current information are included in this phase.

Prepare reusable services and APIs for:

- Phase 7: Advanced Student Performance Analytics
- Phase 8: Personalized AI Learning and Study Planner
- Phase 9: Current Affairs and Notifications
- Phase 10: Complete Enterprise Admin Portal

## 35. Final Execution Instructions

Do not stop after generating a plan, mockup or sample code.

Implement the complete Phase 6 functionality in the existing application.

Run the application and verify the end-to-end workflow:

Approved student login
→ Open AI Copilot
→ Ask a question
→ Understand conversation context
→ Select AI processing strategy
→ Retrieve authorized knowledge
→ Generate Gemini response
→ Stream response
→ Display verified sources
→ Save conversation
→ Ask follow-up question
→ Upload document
→ Analyse completed test results
→ Save personal learning notes
→ Record AI usage
→ Display administrator analytics.

Resolve build errors, TypeScript errors, Python errors, migration errors and integration issues.

Update:

- README.md
- PROJECT_CONTEXT.md
- DEVELOPMENT_STATUS.md
- DATABASE_SCHEMA.md
- API_DOCUMENTATION.md
- AI_COPILOT_ARCHITECTURE.md
- GEMINI_INTEGRATION_GUIDE.md
- RAG_RETRIEVAL_GUIDE.md
- CONVERSATION_MEMORY_GUIDE.md
- AI_PROMPT_MANAGEMENT_GUIDE.md
- AI_SECURITY_GUIDE.md
- AI_COST_OPTIMIZATION.md
- AI_EVALUATION_REPORT.md

Generate PHASE_6_IMPLEMENTATION_REPORT.md containing:

1. Implementation summary.
2. Completed functionality.
3. Modified files.
4. Database schema changes.
5. Implemented API endpoints.
6. AI orchestration architecture.
7. Configured Gemini models and supported capabilities.
8. RAG retrieval implementation.
9. Conversation memory implementation.
10. Document intelligence functionality.
11. Multilingual support.
12. Mock test integration.
13. AI administration functionality.
14. Actual AI evaluation results.
15. Actual load testing results.
16. Gemini API usage.
17. Security controls.
18. Automated test results.
19. Commands to run the application.
20. Remaining issues and limitations.

Mark Phase 6 as complete only after functional verification.

Do not proceed to Phase 7.
```text
.
├── backend/                # FastAPI API, Alembic migrations, Celery workers, extraction/OCR & RAG services
├── frontend/               # React + TypeScript + Vite bilingual SaaS frontend + Playwright E2E
├── infrastructure/         # PostgreSQL init scripts & reference Nginx config
├── scripts/                # Cross-platform startup & test scripts
├── docs/                   # Phase 1 architecture notes
├── tests/                  # Backend pytest integration & unit test suite
├── docker-compose.yml      # Full local multi-service development environment
├── .env.example            # Environment configuration template
├── DATABASE_SCHEMA.md      # PostgreSQL + pgvector schema documentation (Phases 1-4)
├── API_DOCUMENTATION.md    # REST API documentation (Phases 1-4)
├── STUDY_MATERIAL_ARCHITECTURE.md
├── PREVIOUS_YEAR_PAPER_GUIDE.md
├── CONTENT_GENERATION_GUIDE.md
├── CONTENT_REVIEW_GUIDE.md
├── KNOWLEDGE_BASE_ARCHITECTURE.md
├── DOCUMENT_INGESTION_GUIDE.md
├── GEMINI_INTEGRATION_GUIDE.md
├── KNOWLEDGE_SOURCE_REGISTRY.md
├── RAG_EVALUATION_REPORT.md
├── PROJECT_CONTEXT.md      # Persistent architectural context
└── DEVELOPMENT_STATUS.md   # Phase-by-phase engineering log
```

## Quick Start

1. Copy `.env.example` to `.env` and fill in local development credentials:
   ```bash
   cp .env.example .env
   ```
2. Start all services with Docker Compose:
   ```bash
   docker compose up -d --build
   ```
3. Create the initial Super Administrator (interactive CLI, never hardcoded):
   ```bash
   docker compose exec backend python -m app.scripts.create_super_admin
   ```
4. Optionally discover & queue official TNPSC documents (quarantined as `DRAFT` / `PENDING_REVIEW` until administrator review):
   ```bash
   docker compose exec -T backend python -m app.scripts.populate_official_kb
   ```
5. Optionally run controlled Phase 4 initial study material & official PYQ baseline verification:
   ```bash
   docker compose exec -T backend python -m app.scripts.populate_phase4_library
   ```
6. Verify endpoints:
   - Frontend: `http://localhost:5173` (or configured `FRONTEND_HOST_PORT`)
   - Backend Swagger Docs: `http://localhost:8000/docs` (or configured `BACKEND_HOST_PORT`)
   - Health & Readiness: `GET /api/v1/health`, `GET /api/v1/ready`
   - MinIO Console: `http://localhost:9001`

## Running Automated Tests

- **Backend Pytest:**
  ```bash
  docker compose exec -T backend python -m pytest /app/tests/backend -v
  ```
- **Frontend Typecheck, Vitest & Build:**
  ```bash
  cd frontend && npm run typecheck && npm test -- --run && npm run build
  ```
- **Playwright E2E (with stack running):**
  ```bash
  cd frontend && npx playwright test
  ```

## Phase 7 — Student Performance Analytics & Learning Intelligence

- **Student Analytics Workspace:** `/dashboard/analytics` (`PerformanceAnalyticsPage.tsx`) + upgraded Student Overview (`StudentOverviewPage.tsx`)
- **Admin Analytics Intelligence:** `/admin/analytics` (`AdminAnalyticsPage.tsx`)
- **Phase 7 Load Test:**
  ```bash
  docker compose exec -T backend python -m app.scripts.load_test_analytics
  ```
- **Phase 7 Documentation:** See `ANALYTICS_ARCHITECTURE.md`, `ANALYTICS_METRIC_DEFINITIONS.md`, `TOPIC_MASTERY_ALGORITHM.md`, `LEARNING_ACTIVITY_TRACKING.md`, `AI_PERFORMANCE_INSIGHTS_GUIDE.md`, `LEADERBOARD_RULES.md`, `ANALYTICS_DATA_QUALITY.md`, `ANALYTICS_PERFORMANCE_REPORT.md`, and `PHASE_7_IMPLEMENTATION_REPORT.md`.

## Phase 8 — Personalized AI Learning, Adaptive Study Planner & Revision Engine

- **Student Workspaces:** `/dashboard/my-learning`, `/dashboard/study-planner`, `/dashboard/study-calendar`, `/dashboard/adaptive-practice`, `/dashboard/revision`
- **Admin Governance:** `/admin/adaptive-learning`
- **Phase 8 Load Test:**
  ```bash
  docker compose exec -T backend python -m app.scripts.load_test_adaptive_learning
  ```
- **Phase 8 Documentation:** See `ADAPTIVE_LEARNING_ARCHITECTURE.md`, `STUDY_PLANNER_GUIDE.md`, `STUDY_SCHEDULING_ALGORITHM.md`, `LEARNING_PRIORITY_ENGINE.md`, `SPACED_REPETITION_GUIDE.md`, `ADAPTIVE_PRACTICE_GUIDE.md`, `AI_LEARNING_COACH_GUIDE.md`, `LEARNING_EFFECTIVENESS_REPORT.md`, and `PHASE_8_IMPLEMENTATION_REPORT.md`.

## Phases 9–12 — Current Affairs, Enterprise Admin, Security & Production Deployment

- **Current Affairs & Notifications:** `/dashboard/current-affairs`, `/dashboard/settings`, `/admin/current-affairs`
- **Enterprise Admin Portal:** `/admin` (`AdminOverviewPage` with live executive telemetry), `/api/v1/admin/enterprise/*`
- **Production Deployment:** `docker-compose.prod.yml`, `infrastructure/nginx/nginx.prod.conf`, `.github/workflows/ci-cd.yml`, `scripts/backup_postgres.sh`, `scripts/restore_postgres.sh`
- **Health Probes:** `/health`, `/health/live`, `/health/ready`, `/api/v1/health`, `/api/v1/ready`
- **Final Reports:** See `FINAL_APPLICATION_AUDIT.md`, `ERROR_TRACKING_REGISTER.md`, `RELEASE_READINESS_CHECKLIST.md`, and `FINAL_IMPLEMENTATION_REPORT.md`.
