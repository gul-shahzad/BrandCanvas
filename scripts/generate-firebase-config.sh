#!/bin/bash

# generate-firebase-config.sh
# Generates frontend/src/lib/firebase.ts from Terraform outputs
# Run this after applying Terraform to update Firebase configuration

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

print_info() {
  echo -e "${GREEN}[INFO]${NC} $1"
}

print_error() {
  echo -e "${RED}[ERROR]${NC} $1"
}

print_warning() {
  echo -e "${YELLOW}[WARNING]${NC} $1"
}

# Change to terraform directory
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
TERRAFORM_DIR="$PROJECT_ROOT/terraform"
FRONTEND_DIR="$PROJECT_ROOT/frontend/src/lib"

if [ ! -d "$TERRAFORM_DIR" ]; then
  print_error "Terraform directory not found at: $TERRAFORM_DIR"
  exit 1
fi

if [ ! -d "$FRONTEND_DIR" ]; then
  print_error "Frontend directory not found at: $FRONTEND_DIR"
  exit 1
fi

cd "$TERRAFORM_DIR"

print_info "Extracting Firebase configuration from Terraform outputs..."

# Check if jq is installed
if ! command -v jq &> /dev/null; then
  print_error "jq is not installed. Please install jq first."
  echo "  - macOS: brew install jq"
  echo "  - Ubuntu/Debian: sudo apt-get install jq"
  echo "  - https://jqlang.github.io/jq/download/"
  exit 1
fi

# Get Firebase config values from Terraform outputs
if ! API_KEY=$(terraform output -json firebase_config 2>/dev/null | jq -r '.apiKey // empty'); then
  print_error "Failed to get Firebase config from Terraform outputs"
  print_error "Make sure you've run 'terraform apply' first"
  exit 1
fi

AUTH_DOMAIN=$(terraform output -json firebase_config 2>/dev/null | jq -r '.authDomain // empty')
PROJECT_ID=$(terraform output -json firebase_config 2>/dev/null | jq -r '.projectId // empty')
STORAGE_BUCKET=$(terraform output -json firebase_config 2>/dev/null | jq -r '.storageBucket // empty')
MESSAGING_SENDER_ID=$(terraform output -json firebase_config 2>/dev/null | jq -r '.messagingSenderId // empty')
APP_ID=$(terraform output -json firebase_config 2>/dev/null | jq -r '.appId // empty')
MEASUREMENT_ID=$(terraform output -json firebase_config 2>/dev/null | jq -r '.measurementId // empty')

# Validate that we got the required values
if [ -z "$API_KEY" ] || [ -z "$AUTH_DOMAIN" ] || [ -z "$PROJECT_ID" ]; then
  print_error "Could not extract Firebase config from Terraform outputs"
  print_error "Required fields (apiKey, authDomain, projectId) are missing"
  exit 1
fi

print_info "Generating $FRONTEND_DIR/firebase.ts..."

# Backup existing file if it exists
if [ -f "$FRONTEND_DIR/firebase.ts" ]; then
  BACKUP_FILE="$FRONTEND_DIR/firebase.ts.backup.$(date +%Y%m%d_%H%M%S)"
  cp "$FRONTEND_DIR/firebase.ts" "$BACKUP_FILE"
  print_warning "Existing firebase.ts backed up to: $BACKUP_FILE"
fi

# Generate firebase.ts
cat > "$FRONTEND_DIR/firebase.ts" <<EOF
import { initializeApp } from "firebase/app";
import { getAuth, GoogleAuthProvider } from "firebase/auth";
import { getAnalytics } from "firebase/analytics";

const firebaseConfig = {
  apiKey: "${API_KEY}",
  authDomain: "${AUTH_DOMAIN}",
  projectId: "${PROJECT_ID}",
  storageBucket: "${STORAGE_BUCKET}",
  messagingSenderId: "${MESSAGING_SENDER_ID}",
  appId: "${APP_ID}",
  measurementId: "${MEASUREMENT_ID}"
};

const app = initializeApp(firebaseConfig);
export const auth = getAuth(app);
export const googleProvider = new GoogleAuthProvider();
export const analytics = typeof window !== 'undefined' ? getAnalytics(app) : null;
EOF

print_info "✓ Firebase configuration file created successfully!"
print_info "Location: $FRONTEND_DIR/firebase.ts"
echo
print_info "Configuration:"
echo "  Project ID: $PROJECT_ID"
echo "  Auth Domain: $AUTH_DOMAIN"
echo "  App ID: $APP_ID"
