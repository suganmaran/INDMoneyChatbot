"""
INDMoneyChatbot - simple CLI chatbot starter.

This is a placeholder chatbot with rule-based responses.
Extend it with real INDmoney integrations, APIs, or an LLM as needed.
"""

from __future__ import annotations


def get_response(user_input: str) -> str:
    text = user_input.strip().lower()

    if not text:
        return "Please type a message so I can help."

    if any(word in text for word in ["hi", "hello", "hey", "namaste"]):
        return (
            "Hello! I'm INDMoneyChatbot. I can help with basic questions about "
            "portfolio tracking, investments, and market info. How can I help you today?"
        )

    if "portfolio" in text or "holding" in text or "holdings" in text:
        return (
            "Portfolio tip: you can track your investments in one place and review "
            "allocation regularly. (This is a starter response—connect real portfolio data here.)"
        )

    if "stock" in text or "market" in text or "price" in text:
        return (
            "I can help with market-related questions. For live prices or recommendations, "
            "connect a market data API. Note: this bot does not provide financial advice."
        )

    if "mutual fund" in text or "sip" in text:
        return (
            "For mutual funds or SIPs, consider your goals, risk tolerance, and time horizon. "
            "(Add fund lookup and SIP calculators here.)"
        )

    if "help" in text or "support" in text:
        return (
            "I can assist with:\n"
            "- Portfolio questions\n"
            "- Stocks/market info (placeholder)\n"
            "- Mutual funds/SIP basics\n"
            "Type 'exit' to quit."
        )

    if text in {"exit", "quit", "bye"}:
        return "Goodbye! Thanks for using INDMoneyChatbot."

    return (
        "I'm not sure about that yet. Try asking about portfolio, stocks, mutual funds, "
        "or type 'help'. (You can expand my intents in main.py.)"
    )


def main() -> None:
    print("INDMoneyChatbot")
    print("Type 'help' for options, or 'exit' to quit.\n")

    while True:
        try:
            user_input = input("You: ")
        except (EOFError, KeyboardInterrupt):
            print("\nBot: Goodbye!")
            break

        response = get_response(user_input)
        print(f"Bot: {response}")

        if user_input.strip().lower() in {"exit", "quit", "bye"}:
            break


if __name__ == "__main__":
    main()
