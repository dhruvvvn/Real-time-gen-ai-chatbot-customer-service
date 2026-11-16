"""Task 5 - Sentiment analysis, conversation sentiment tracking and tone policy."""
from chatbot.sentiment.analyzer import SentimentAnalyzer, SentimentResult, sentiment_analyzer
from chatbot.sentiment.policy import ToneDirective, decide_tone
from chatbot.sentiment.tracker import SentimentTrend, compute_trend

__all__ = [
    "SentimentAnalyzer", "SentimentResult", "sentiment_analyzer",
    "ToneDirective", "decide_tone", "SentimentTrend", "compute_trend",
]
