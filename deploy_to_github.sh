#!/bin/bash

# ETH Grid Bot v2.3.1 - GitHub Deployment Script

echo "🚀 Deploying ETH Grid Bot v2.3.1 to GitHub..."
echo ""

# Check if git is installed
if ! command -v git &> /dev/null; then
    echo "❌ Error: git is not installed"
    echo "Install with: sudo apt-get install git"
    exit 1
fi

# Repository name
REPO_NAME="eth-grid-bot-v231"

# Check if already initialized
if [ -d ".git" ]; then
    echo "✓ Git repository already initialized"
else
    echo "Initializing git repository..."
    git init
    echo "✓ Git initialized"
fi

# Create .gitignore if it doesn't exist
if [ ! -f ".gitignore" ]; then
    echo "Creating .gitignore..."
    cat > .gitignore << 'EOF'
# Logs
logs/
*.log

# Python
__pycache__/
*.py[cod]
*$py.class
*.so
.Python
build/
develop-eggs/
dist/
downloads/
eggs/
.eggs/
lib/
lib64/
parts/
sdist/
var/
wheels/
*.egg-info/
.installed.cfg
*.egg

# Virtual Environment
venv/
ENV/
env/

# IDE
.vscode/
.idea/
*.swp
*.swo
*~

# Environment variables
.env
.env.local

# OS
.DS_Store
Thumbs.db

# Secrets - NEVER COMMIT
*_api_key.txt
*_api_secret.txt
*_telegram_token.txt
config.json
secrets.json

# Temporary files
tmp/
temp/
*.tmp
EOF
    echo "✓ .gitignore created"
fi

# Add all files
echo ""
echo "Adding files to git..."
git add .
echo "✓ Files added"

# Commit
echo ""
echo "Creating initial commit..."
git commit -m "Initial release: v2.3.1 - ETH-Based Grid Bot with Compounding

Features:
- Pure profit compounding (80/20 split)
- Asymmetric grid (-1% buy / +1.5% sell)
- Auto balance detection
- Telegram notifications
- Daily summaries
- Production tested and profitable

Live Results (52 hours):
- Win rate: 100%
- ROI: 1.41%
- Profit: \$13.95
- Trade size growth: +21.3%

Status: Production Ready ✅"

echo "✓ Initial commit created"

# Instructions for GitHub
echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "📦 NEXT STEPS:"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
echo "1. Create a new repository on GitHub:"
echo "   - Go to: https://github.com/new"
echo "   - Repository name: $REPO_NAME"
echo "   - Description: ETH-Based Compounding Grid Bot - Production Tested"
echo "   - Visibility: Public or Private (your choice)"
echo "   - Do NOT initialize with README (we have one)"
echo ""
echo "2. After creating the repository, run:"
echo "   git remote add origin https://github.com/YOUR_USERNAME/$REPO_NAME.git"
echo "   git branch -M main"
echo "   git push -u origin main"
echo ""
echo "3. Or if you prefer SSH:"
echo "   git remote add origin git@github.com:YOUR_USERNAME/$REPO_NAME.git"
echo "   git branch -M main"
echo "   git push -u origin main"
echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "✅ Local repository ready for GitHub!"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
