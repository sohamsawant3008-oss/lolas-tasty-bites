# Lolas Tasty Bites Full-Stack Website

## Run locally

1. Install requirements:
   `py -m pip install -r requirements.txt`
2. Start the backend:
   `py app.py`
3. Open in browser:
   `http://localhost:5000`
4. Admin dashboard:
   `http://localhost:5000/admin`
5. To publish product changes from the dashboard, set `GITHUB_CONTENT_TOKEN` to a fine-grained GitHub token with Contents read/write permission for this repository.

## Features

- Menu and cart checkout
- Order submission to backend
- SQLite database for order storage
- Admin dashboard to edit featured product details and view all orders
- WhatsApp order message generation
- UPI QR payment flow
- Customer reviews with star ratings, published immediately

## Deploy to Render

Create a web service from this repository using `render.yaml`. Set `SECRET_KEY` to a long random value and `ADMIN_PASSWORD` to a strong password in the Render dashboard before deploying. Production startup fails if either secret is missing.

On Render's free plan, the local SQLite database is temporary. Orders and reviews may be lost when the service restarts or redeploys; use persistent database storage for durable records.

## Admin dashboard setup

The private dashboard is available at `/admin`. `ADMIN_PASSWORD` and `SECRET_KEY` must be set in the Render environment. To let the dashboard publish product edits, create a fine-grained GitHub token limited to `sohamsawant3008-oss/lolas-tasty-bites` with repository **Contents: Read and write** permission, then save it in Render as `GITHUB_CONTENT_TOKEN`. Do not put the token in source code or share it in chat.

The dashboard commits featured product changes to `products.json` on `main`; Render then deploys the new commit. Use a public HTTPS image URL or a file already under `/static/images/` for product photos. Render may take a few minutes to finish each deployment.
