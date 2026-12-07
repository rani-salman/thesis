<!-- Use this file to provide workspace-specific custom instructions to Copilot. For more details, visit https://code.visualstudio.com/docs/copilot/copilot-customization#_use-a-githubcopilotinstructionsmd-file -->

# Arabic E-commerce Chatbot Project Instructions

This project implements an Arabic e-commerce chatbot system with AraGPT integration for mobile phone sales.

## Key Components:
- **Language**: Primary language is Arabic (العربية) for customer interactions
- **LLM Integration**: Use AraGPT or Arabic-capable models for natural language processing
- **Data Structure**: JSON-based product database with mobile phone specifications
- **Architecture**: Pipeline-based approach with modular components

## Code Style Guidelines:
- Use descriptive variable names in English for code clarity
- Add Arabic comments for user-facing text and prompts
- Follow PEP 8 for Python code formatting
- Implement proper error handling for Arabic text processing
- Use type hints for better code documentation

## AI Model Integration:
- Prioritize Arabic language models (AraGPT, mARBERT, etc.)
- Implement fallback mechanisms for English when Arabic models fail
- Use proper tokenization for Arabic text
- Handle right-to-left (RTL) text processing

## Business Logic:
- Focus on mobile phone/smartphone product domain
- Implement slot-filling for: Brand, Color, Price, RAM, Camera, etc.
- Use conversational AI patterns for sales dialogue
- Include product recommendation and upselling features
