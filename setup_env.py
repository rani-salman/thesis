"""
Environment Setup Script
Sets up the Python environment and installs required packages
"""

import subprocess
import sys
import os
from pathlib import Path


def run_command(command):
    """Run a shell command and return success status"""
    try:
        result = subprocess.run(command, shell=True, check=True, capture_output=True, text=True)
        print(f"✅ {command}")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Error running: {command}")
        print(f"Error: {e.stderr}")
        return False


def setup_environment():
    """Setup Python environment and install packages"""
    print("🔧 Setting up Arabic E-commerce Chatbot Environment")
    print("=" * 50)
    
    # Check Python version
    python_version = sys.version_info
    if python_version.major < 3 or (python_version.major == 3 and python_version.minor < 8):
        print("❌ Python 3.8+ is required")
        return False
    
    print(f"✅ Python {python_version.major}.{python_version.minor}.{python_version.micro}")
    
    # Create logs directory
    logs_dir = Path("logs")
    logs_dir.mkdir(exist_ok=True)
    print("✅ Created logs directory")
    
    # Install packages
    print("\n📦 Installing Python packages...")
    
    packages = [
        "openai>=1.0.0",
        "pandas>=2.0.0", 
        "transformers>=4.30.0",
        "torch>=2.0.0",
        "python-dotenv>=1.0.0",
        "fastapi>=0.100.0",
        "uvicorn>=0.22.0",
        "pydantic>=2.0.0",
        "pytest>=7.4.0"
    ]
    
    for package in packages:
        if not run_command(f"pip install {package}"):
            print(f"⚠️  Failed to install {package}, continuing...")
    
    print("\n🌟 Environment setup complete!")
    print("\n📋 Next steps:")
    print("1. Set your OpenAI API key: export OPENAI_API_KEY=your_key_here")
    print("2. Run CLI test: python main.py cli")
    print("3. Run API server: python main.py api")
    print("4. Run quick test: python main.py test")
    
    return True


if __name__ == "__main__":
    setup_environment()
