I've been building Riviera Concierge AI, a local hotel assistant prototype inspired by hospitality workflows in Antalya.

It combines NVIDIA Nemotron, n8n, Python and SQLite. The assistant uses tools to retrieve hotel information, check synthetic room availability, return server-calculated prices and save non-binding demo inquiries.

My focus has been on the connection between language and reliable application behavior: validating dates, handling missing information, keeping prices outside the model, making retries idempotent and distinguishing an API action from a conversational answer.

The new reception dashboard lets staff review, approve or reject an agent-created inquiry. Staff access is separate from the agent tools, and decisions are recorded against the reviewed request version with event history. The agent reads the actual stored outcome when the guest asks for status.

The repository includes the workflow, business API, staff dashboard, automated backend tests and a checklist for evaluating the agent in multiple languages.

All hotel data and prices are synthetic. This is a portfolio prototype, with no real booking or payment integration.

Repository: [replace with your GitHub repository URL]

#ArtificialIntelligence #AIAgents #NVIDIA #n8n #Python #HospitalityTech
