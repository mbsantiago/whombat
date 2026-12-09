# This script is used to update the front end of the website

# Move to the root directory of the backend
cd back

# Delete the old static files
if (Test-Path src/whombat/statics/*) {
    Remove-Item -Path src/whombat/statics/* -Recurse -Force
}

# Go to the root directory of the frontend
cd ../front

# Install the dependencies
pnpm install --frozen-lockfile

# Run the build script
pnpm run build

# Make sure the statics folder exists
if (-not (Test-Path "../back/src/whombat/statics")) {
    New-Item -Path "../back/src/whombat/statics" -ItemType Directory | Out-Null
}

# Move the static files to the backend
Move-Item -Path out/* -Destination ../back/src/whombat/statics/ -Force
