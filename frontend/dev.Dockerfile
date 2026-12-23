# Build and test image for the web app. Production uses its own image.
FROM node:24-bookworm-slim
# Same Playwright version as package.json, so the browser matches the test library.
RUN npx --yes playwright@1.66.1 install --with-deps --only-shell chromium \
  && rm -rf /var/lib/apt/lists/* /root/.npm
WORKDIR /repo/frontend
