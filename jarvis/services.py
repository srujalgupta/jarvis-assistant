from __future__ import annotations

import os
from jarvis.config import load_config
from jarvis.logger import get_logger

logger = get_logger(__name__)

def get_weather(city: str = None) -> str:
    """Get weather information using Open-Meteo API (free, no key needed)."""
    try:
        import requests
        
        if not city:
            city = "New York"
        
        # Geocode the city using Open-Meteo's geocoding API
        geo_url = "https://geocoding-api.open-meteo.com/v1/search"
        geo_params = {"name": city, "count": 1, "language": "en", "format": "json"}
        geo_response = requests.get(geo_url, params=geo_params, timeout=5)
        geo_data = geo_response.json()
        
        if not geo_data.get("results"):
            return f"Could not find city: {city}. Try a major city name."
        
        location = geo_data["results"][0]
        lat, lon = location["latitude"], location["longitude"]
        location_name = f"{location['name']}, {location.get('country', '')}"
        
        # Get weather data
        weather_url = "https://api.open-meteo.com/v1/forecast"
        weather_params = {
            "latitude": lat,
            "longitude": lon,
            "current": "temperature_2m,weather_code,wind_speed_10m",
            "temperature_unit": "fahrenheit"
        }
        weather_response = requests.get(weather_url, params=weather_params, timeout=5)
        weather_data = weather_response.json()
        
        current = weather_data["current"]
        temp = current["temperature_2m"]
        wind = current["wind_speed_10m"]
        
        # Interpret weather code
        weather_code = current["weather_code"]
        weather_descriptions = {
            0: "Clear sky", 1: "Mostly clear", 2: "Partly cloudy", 3: "Overcast",
            45: "Foggy", 48: "Foggy", 51: "Light drizzle", 53: "Moderate drizzle",
            61: "Light rain", 63: "Moderate rain", 65: "Heavy rain",
            71: "Light snow", 73: "Moderate snow", 75: "Heavy snow",
            80: "Light showers", 81: "Moderate showers", 82: "Heavy showers",
            95: "Thunderstorm", 96: "Thunderstorm with hail", 99: "Thunderstorm with hail"
        }
        weather = weather_descriptions.get(weather_code, "Unknown")
        
        return f"Weather in {location_name}: {weather}, {temp:.1f}°F, Wind {wind:.1f} mph"
    except Exception as exc:
        logger.warning("Weather API failed: %s", exc)
        return f"Could not fetch weather: {exc}. Make sure you have internet and requests library installed."


def get_news(topics: list = None) -> str:
    """Get news headlines using NewsAPI (if key exists) or Google News RSS as fallback."""
    try:
        import requests
        
        config = load_config()
        api_key = os.getenv("NEWSAPI_KEY") or config.get("newsapi_key", "")
        
        if api_key:
            url = "https://newsapi.org/v2/top-headlines"
            params = {"country": "us", "pageSize": 5, "apiKey": api_key}
            response = requests.get(url, params=params, timeout=5)
            
            if response.status_code == 200:
                data = response.json()
                articles = data.get("articles", [])
                if articles:
                    headlines = [f"- {article['title']}" for article in articles[:3]]
                    return "Latest News Headlines:\n" + "\n".join(headlines)

        # Fallback to free Google News RSS if no key or API failed
        import feedparser
        rss_url = "https://news.google.com/rss?hl=en-US&gl=US&ceid=US:en"
        feed = feedparser.parse(rss_url)
        if feed.entries:
            headlines = [f"- {entry.title}" for entry in feed.entries[:3]]
            return "Latest News Headlines (Free RSS):\n" + "\n".join(headlines)
            
        return "No news articles found."
    except Exception as exc:
        logger.warning("News API failed: %s", exc)
        return f"Could not fetch news: {exc}."


def convert_units(value: float, from_unit: str, to_unit: str) -> str:
    """Convert units (temperature, length, weight)."""
    conversions = {
        ("celsius", "fahrenheit"): lambda x: x * 9/5 + 32,
        ("fahrenheit", "celsius"): lambda x: (x - 32) * 5/9,
        ("meters", "feet"): lambda x: x * 3.28084,
        ("feet", "meters"): lambda x: x / 3.28084,
        ("kilograms", "pounds"): lambda x: x * 2.20462,
        ("pounds", "kilograms"): lambda x: x / 2.20462,
    }
    key = (from_unit.lower(), to_unit.lower())
    if key in conversions:
        result = conversions[key](value)
        return f"{value} {from_unit.upper()} = {result:.2f} {to_unit.upper()}"
    return f"I can convert temperature (celsius/fahrenheit), length (meters/feet), and weight (kilograms/pounds)."


def get_currency_rate(from_currency: str, to_currency: str) -> str:
    """Get currency exchange rate using ExchangeRate-API (free tier available)."""
    try:
        import requests
        
        from_curr = from_currency.upper()
        to_curr = to_currency.upper()
        
        # ExchangeRate-API free endpoint (1500 requests/month)
        url = f"https://api.exchangerate-api.com/v4/latest/{from_curr}"
        response = requests.get(url, timeout=5)
        
        if response.status_code != 200:
            return f"Could not fetch exchange rate for {from_curr}. Check currency codes (e.g., USD, EUR, GBP)."
        
        data = response.json()
        rates = data.get("rates", {})
        
        if to_curr not in rates:
            return f"Currency {to_curr} not found. Try common ones like USD, EUR, GBP, JPY."
        
        rate = rates[to_curr]
        return f"1 {from_curr} = {rate:.4f} {to_curr}"
    except Exception as exc:
        logger.warning("Currency API failed: %s", exc)
        return f"Could not fetch exchange rates: {exc}. Make sure you have internet and requests library installed."
