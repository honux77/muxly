#!/usr/bin/env bash
# Usage: bash release.sh [version]
# Example: bash release.sh 1.0.0
set -e

VERSION="${1}"

if [ -z "$VERSION" ]; then
    echo "Usage: bash release.sh <version>"
    echo "Example: bash release.sh 1.0.0"
    exit 1
fi

# Validate semver-ish format
if ! echo "$VERSION" | grep -qE '^[0-9]+\.[0-9]+\.[0-9]+$'; then
    echo "Error: version must be in X.Y.Z format (e.g. 1.0.0)"
    exit 1
fi

TAG="v${VERSION}"

# Check if tag already exists
if git rev-parse "$TAG" >/dev/null 2>&1; then
    echo "Error: tag $TAG already exists. Choose a different version."
    exit 1
fi

echo "==> Staging all changes..."
git add -A

# Commit only if there are staged changes
if ! git diff --cached --quiet; then
    git commit -m "Release $TAG"
fi

echo "==> Creating tag $TAG..."
git tag "$TAG"

echo "==> Pushing commits and tag to origin..."
git push origin HEAD
git push origin "$TAG"

echo ""
echo "Done! GitHub Actions will now build and publish the release."
echo "Track progress at: https://github.com/honux77/muxly/actions"
echo "Release will appear at: https://github.com/honux77/muxly/releases/tag/$TAG"
