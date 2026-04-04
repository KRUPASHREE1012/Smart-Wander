#!/usr/bin/env python3
"""
Test script to demonstrate PR review agent capabilities.
This file contains various patterns that the agents will detect.
"""

import subprocess
import requests

def risky_function():
    """Function with multiple code quality issues."""

    # Missing timeout in HTTP request (reviewer agent will flag this)
    response = requests.get("https://api.example.com/data")
    print("Response:", response.text)  # Debug print (reviewer agent flags prints)

    # Broad exception handling (reviewer agent flags this)
    try:
        result = subprocess.run(["ls", "-la"], shell=True)  # shell=True is risky (deep policy flags this)
    except Exception as e:  # Broad exception (reviewer agent flags this)
        print("Error:", e)

    # Potential hardcoded secret (reviewer agent flags this)
    api_key = "sk-1234567890abcdef"  # Looks like a secret

    # Dynamic code execution (reviewer agent flags this)
    user_input = "print('Hello')"
    eval(user_input)  # Dangerous eval

    return "Test completed"

if __name__ == "__main__":
    risky_function()