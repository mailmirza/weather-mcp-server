"""Weather MCP server (FastMCP).

Demonstrates tools with typed parameters and defaults, input validation, error handling,
a resource, a prompt, and optional GitHub OAuth. Weather data comes from Open-Meteo (no API key).
"""
import os

import requests
from fastmcp import FastMCP

# Optional: protect the server with GitHub OAuth. Enabled only when credentials are set.
# MCP_BASE_URL must be the public https URL clients connect to, and the GitHub OAuth app's
# callback URL must be <MCP_BASE_URL>/auth/callback. See docs/auth.md.
auth = None
if os.getenv("GITHUB_CLIENT_ID") and os.getenv("GITHUB_CLIENT_SECRET"):
    from fastmcp.server.auth.providers.github import GitHubProvider

    auth = GitHubProvider(
        client_id=os.environ["GITHUB_CLIENT_ID"],
        client_secret=os.environ["GITHUB_CLIENT_SECRET"],
        base_url=os.getenv("MCP_BASE_URL", "http://localhost:8000"),
    )

mcp = FastMCP("Weather MCP Server", auth=auth)


@mcp.tool
def add(a: int, b: int) -> int:
    """Add two numbers together."""
    return a + b


@mcp.tool
def get_word_count(text: str) -> int:
    """Count the number of words in a piece of text."""
    return len(text.split())


@mcp.tool
def get_weather(latitude: float, longitude: float, unit: str = "celsius") -> dict:
    """Get current weather for a given latitude and longitude.

    Args:
        latitude: Latitude coordinate, must be between -90 and 90
        longitude: Longitude coordinate, must be between -180 and 180
        unit: Temperature unit, either 'celsius' or 'fahrenheit'
    """
    if not (-90 <= latitude <= 90):
        raise ValueError(f"Invalid latitude {latitude}. Must be between -90 and 90.")
    if not (-180 <= longitude <= 180):
        raise ValueError(f"Invalid longitude {longitude}. Must be between -180 and 180.")
    if unit not in ("celsius", "fahrenheit"):
        raise ValueError(f"Invalid unit '{unit}'. Must be 'celsius' or 'fahrenheit'.")

    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "current": "temperature_2m,wind_speed_10m,relative_humidity_2m",
        "temperature_unit": unit
    }
    try:
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
    except requests.exceptions.Timeout:
        raise RuntimeError("Weather service timed out. Please try again.")
    except requests.exceptions.RequestException as e:
        raise RuntimeError(f"Weather service error: {e}")

    data = response.json()
    current = data["current"]
    return {
        "temperature": current["temperature_2m"],
        "unit": unit,
        "wind_speed_kmh": current["wind_speed_10m"],
        "humidity_percent": current["relative_humidity_2m"]
    }

@mcp.resource("config://server-info")
def server_info() -> str:
    """Basic info about this MCP server."""
    return "This is a learning MCP server built with FastMCP."

@mcp.prompt
def weather_report(city: str) -> str:
    """Generate a prompt asking for a friendly weather report for a city."""
    return f"Please look up the weather for {city} using your weather tool, then give me a short, friendly summary as if you were a local news weather reporter."

if __name__ == "__main__":
    # Default is stdio: the MCP client launches this script itself (safest for local use).
    # Set MCP_TRANSPORT=http to serve over the network, e.g. behind Caddy or nginx on a VPS.
    if os.getenv("MCP_TRANSPORT", "stdio") == "http":
        mcp.run(
            transport="http",
            host=os.getenv("MCP_HOST", "127.0.0.1"),
            port=int(os.getenv("MCP_PORT", "8000")),
        )
    else:
        mcp.run()
