# Flask User Authentication API

A RESTful user authentication API built with Flask and Python. It provides secure user registration, email verification, JWT-based authentication, password management, session management and profile management.

## Features

### Authentication
- User registration and login.
- Password hashing and verification.
- Email verification.
- Resend email verification.
- Forgot password and password reset.
- Change password.
- JWT access and refresh tokens.
- Secure HTTP-only authentication cookies.
- CSRF protection.

### Session Management
- Track authenticated user sessions.
- Support multiple active devices.
- View active sessions.
- Revoke individual sessions.
- Sign out from other devices.
- Sign out from all devices.
- Automatic session expiration.
- JWT token revocation.

### User Profile
- Retrieve authenticated user profile.
- Update profile information.
- Upload profile photos.
- Remove profile photos.
- Cloudinary image storage.

### Additional Features
- API health-check endpoint.
- Role-based user records.
- Email notifications.
- API rate limiting.
- Database migrations.
- Administrator account creation.

## Technologies

- Python 3.14
- Flask
- Flask-JWT-Extended
- Flask-SQLAlchemy
- Flask-Migrate
- Flask-Mail
- Flask-Limiter
- Flask-CORS
- Flask-Login
- Cloudinary
- SQLite (default database)

## Project Structure

```text
flask-app-api/
│
├── app/
│   ├── models/
│   │   ├── __init__.py
│   │   ├── user.py
│   │   └── auth.py
│   │
│   ├── routes/
│   │   ├── __init__.py
│   │   ├── api.py
│   │   ├── auth.py
│   │   └── user.py
│   │
│   ├── utils/
│   │   ├── email.py
│   │   └── flask_cloudinary.py
│   │
│   ├── __init__.py
│   ├── config.py
│   └── extension.py
│
├── migrations/
│   └── versions/
│
├── .env.example
├── .gitignore
├── create_admin.py
├── main.py
├── requirements.txt
└── README.md
```

## Getting Started

### 1. Clone the repository

```bash
git clone https://github.com/caliphab/flask-auth-api
```

Navigate into the project directory:

```bash
cd flask-app-api
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

Activate it on Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

On Linux or macOS:

```bash
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create your local environment file:

```bash
copy .env.example .env
```

On Linux or macOS:

```bash
cp .env.example .env
```

Update `.env` with your actual configuration.

Required configuration includes:

| Variable | Description |
|---|---|
| `APP_ENV` | Application environment: development or production |
| `SECRET_KEY` | Flask session secret |
| `JWT_SECRET_KEY` | JWT signing secret |
| `DATABASE_URI` | Database connection URI |
| `CORS_ORIGINS` | Allowed frontend origins |
| `MAIL_SERVER` | SMTP server |
| `MAIL_PORT` | SMTP port |
| `MAIL_USERNAME` | SMTP username |
| `MAIL_PASSWORD` | SMTP password |
| `MAIL_DEFAULT_SENDER` | Default email sender |
| `FRONTEND_URL` | Frontend application URL |
| `API_URL` | Backend API URL |
| `CLOUDINARY_CLOUD_NAME` | Cloudinary cloud name |
| `CLOUDINARY_API_KEY` | Cloudinary API key |
| `CLOUDINARY_API_SECRET` | Cloudinary API secret |

Cloudinary credentials are required by the current application initialization.

Never commit your actual `.env` file or expose your secret credentials.

### 5. Initialize the database

Apply the existing database migrations:

```bash
flask --app main db upgrade
```

To generate a migration after modifying database models:

```bash
flask --app main db migrate -m "Describe your changes"
```

Apply the generated migration:

```bash
flask --app main db upgrade
```

### 6. Create an administrator account

Run:

```bash
python create_admin.py
```

Follow the interactive prompts to provide:

- Username
- Email address
- Password
- Password confirmation

The password is entered securely through the terminal.

### 7. Run the application

Set the development environment:

```powershell
$env:APP_ENV = "development"
```

Start the application:

```bash
python main.py
```

The API will be available at:

```text
http://localhost:5000
```

Health check:

```text
GET http://localhost:5000/api/health
```

## API Endpoints

All endpoints use the `/api` prefix.

### Authentication

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/auth/sign-up` | Register a new user |
| GET | `/api/auth/verify-email` | Verify email address |
| POST | `/api/auth/resend-verification` | Resend verification email |
| POST | `/api/auth/sign-in` | Authenticate user |
| POST | `/api/auth/token-refresh` | Refresh access token |
| POST | `/api/auth/change-password` | Change account password |
| POST | `/api/auth/forgot-password` | Request password reset |
| POST | `/api/auth/reset-password` | Reset account password |
| POST | `/api/auth/sign-out` | Sign out current session |
| GET | `/api/auth/sessions` | Retrieve active sessions |
| DELETE | `/api/auth/sessions/{session_id}` | Revoke a session |
| POST | `/api/auth/sessions/signout-others` | Sign out other devices |
| POST | `/api/auth/sessions/signout-all` | Sign out all devices |

### User Profile

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/user/profile` | Retrieve user profile |
| PUT | `/api/user/profile` | Update user profile |
| POST | `/api/user/profile/photo` | Upload profile photo |
| DELETE | `/api/user/profile/photo` | Remove profile photo |

### General

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/health` | Check API availability |

## Authentication and Security

This application uses JWT authentication with cookie-based token storage.

### JWT Cookies

- Access tokens are stored in HTTP-only cookies.
- Refresh tokens are stored in HTTP-only cookies.
- CSRF protection is enabled.
- Production cookies are configured to use secure transport.
- Access tokens and refresh tokens have separate expiration periods.

### Password Security

Passwords are hashed using Werkzeug's password-hashing utilities rather than stored as plain text.

Verification and password-reset tokens are stored as SHA-256 hashes.

### Session Security

Authenticated sessions are tracked in the database.

The application validates:
- Token revocation.
- User account existence.
- Email verification status.
- Session ownership.
- Session revocation.
- Session expiration.

### Profile Image Security

Profile image uploads are restricted to JPEG, PNG and WebP extensions and MIME types, with a maximum file size of 5 MB.

Images are stored using Cloudinary.

## Production Configuration

Set:

```env
APP_ENV=production
```

Production requires valid `SECRET_KEY` and `JWT_SECRET_KEY` values.

The application also enables secure session and JWT cookies in production.

Additional production considerations:

- Use HTTPS.
- Configure a production WSGI server.
- Use a production database such as PostgreSQL when appropriate.
- Configure persistent shared rate-limit storage, such as Redis.
- Restrict CORS to trusted frontend origins.
- Keep all credentials in secure environment variables.
- Configure reliable email delivery.
- Monitor application errors and logs.

The Flask development server should not be used as the production web server.

## Contributing

Contributions, suggestions and improvements are welcome.

1. Fork the repository.
2. Create a feature branch.
3. Make your changes.
4. Test your changes.
5. Submit a pull request.

## License

Choose and add an appropriate open-source license before distributing this project publicly.
