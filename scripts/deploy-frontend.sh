#!/bin/bash

# Deploy frontend script for Brand Aligner 2.0
# This script builds the Next.js app with production environment and deploys to Firebase

set -e  # Exit on any error

echo "🚀 Starting frontend deployment..."

# Change to frontend directory
cd "$(dirname "$0")/../frontend"


echo "📦 Building Next.js app with production environment..."
NEXT_PUBLIC_API_URL=https://brand-aligner-backend-313505496677.europe-west1.run.app NODE_ENV=production npm run build

echo "🔥 Deploying to Firebase..."
firebase deploy --only apphosting


echo "✅ Frontend deployment completed successfully!"