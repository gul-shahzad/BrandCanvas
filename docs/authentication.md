# Firebase Authentication Setup

## Overview
All API endpoints (except health checks) are  protected with Firebase Authentication. The frontend must send a valid Firebase JWT token in the Authorization header.

## Configuration

### Setting up Firebase Admin SDK
The Firebase Admin SDK will use Google Cloud's default credentials automatically

## Frontend Integration

Send the Firebase ID token in the Authorization header:

```javascript
// Get the ID token from Firebase Auth
const idToken = await firebase.auth().currentUser.getIdToken();

// Include in API requests
fetch('https://api.yourdomain.com/api/v1/assets/groups', {
  headers: {
    'Authorization': `Bearer ${idToken}`,
    'Content-Type': 'application/json'
  }
});
```

## Testing with cURL

```bash
# Get a Firebase ID token (you'll need to implement this in your frontend first)
TOKEN="your-firebase-id-token"

# Make authenticated request
curl -H "Authorization: Bearer $TOKEN" \
     -H "Content-Type: application/json" \
     https://api.yourdomain.com/api/v1/campaigns
```

## Error Responses

- `401 Unauthorized` - Invalid or expired token
- `403 Forbidden` - Missing authorization header

## Endpoints

### Protected Endpoints (require authentication):
- `/api/v1/assets/*`
- `/api/v1/campaigns/*`
- `/api/v1/guidelines/*`
- `/api/v1/images/*`
- `/api/v1/video/*`
- `/api/v1/reports/*`

### Public Endpoints (no authentication required):
- `/api/v1/health`
- `/api/v1/health/hello`
- `/` (root)

## User Information

Authenticated endpoints have access to the current user information:
```python
{
  "uid": "firebase-user-id",
  "email": "user@example.com",
  "email_verified": true,
  "name": "User Name",
  "picture": "https://example.com/photo.jpg"
}
```

## Troubleshooting

1. **"Invalid authentication token"** - Token is malformed or signature verification failed
2. **"Token has expired"** - Request a new token from Firebase Auth
3. **"Authorization header missing"** - Ensure the Authorization header is included
4. **"Invalid authentication scheme"** - Use `Bearer` scheme, not `Basic` or others