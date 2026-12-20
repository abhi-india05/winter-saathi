import {
  CognitoIdentityProviderClient,
  ConfirmSignUpCommand,
  InitiateAuthCommand,
  SignUpCommand,
} from '@aws-sdk/client-cognito-identity-provider';
import { APP_CONFIG } from '../../constants/config';
import type { ApiEnvelope, AuthUser } from '../../types';
import { saveFamilySession, type StoredSession } from '../storage/sessionStorage';

function decodeJwtPayload(token: string): Record<string, unknown> {
  const parts = token.split('.');
  if (parts.length !== 3) return {};
  try {
    const normalized = parts[1].replace(/-/g, '+').replace(/_/g, '/');
    const json = atob(normalized);
    return JSON.parse(json) as Record<string, unknown>;
  } catch {
    return {};
  }
}

async function loginWithCognito(email: string, password: string): Promise<StoredSession> {
  if (!APP_CONFIG.userPoolClientId) {
    throw new Error('Amazon Cognito User Pool Client ID is not configured.');
  }
  const client = new CognitoIdentityProviderClient({ region: APP_CONFIG.awsRegion });
  const command = new InitiateAuthCommand({
    AuthFlow: 'USER_PASSWORD_AUTH',
    ClientId: APP_CONFIG.userPoolClientId,
    AuthParameters: {
      USERNAME: email.trim(),
      PASSWORD: password,
    },
  });

  const resp = await client.send(command);
  const authResult = resp.AuthenticationResult;
  const idToken = authResult?.IdToken || authResult?.AccessToken;
  if (!idToken) {
    throw new Error('Cognito did not return a valid session token.');
  }
  const claims = decodeJwtPayload(idToken);
  const expSec = Number(claims.exp || 0);
  const expiresAtMs = expSec > 0 ? expSec * 1000 : Date.now() + 3600 * 1000;
  const user: AuthUser = {
    user_id: String(claims.sub || email),
    email: String(claims.email || email),
    name: String(claims.name || email.split('@')[0]),
    isMock: false,
  };
  const session: StoredSession = { accessToken: idToken, expiresAtMs, user };
  saveFamilySession(session);
  return session;
}

async function loginWithLocalApi(email: string, password: string): Promise<StoredSession> {
  const response = await fetch(`${APP_CONFIG.apiUrl}/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email: email.trim(), password }),
  });
  const envelope = (await response.json()) as ApiEnvelope<{
    access_token: string;
    user: { user_id: string; email: string; name: string };
  }>;

  if (!response.ok || !envelope.ok) {
    throw new Error(
      envelope.error?.message || 'Sign in failed. Please check your email and password.'
    );
  }

  const claims = decodeJwtPayload(envelope.data.access_token);
  const expSec = Number(claims.exp || 0);
  const expiresAtMs = expSec > 0 ? expSec * 1000 : Date.now() + 12 * 3600 * 1000;

  const session: StoredSession = {
    accessToken: envelope.data.access_token,
    expiresAtMs,
    user: {
      user_id: envelope.data.user.user_id,
      email: envelope.data.user.email,
      name: envelope.data.user.name,
      isMock: true,
    },
  };
  saveFamilySession(session);
  return session;
}

async function signUpWithLocalApi(
  name: string,
  email: string,
  password: string
): Promise<{ needsConfirmation: boolean; session: StoredSession }> {
  const response = await fetch(`${APP_CONFIG.apiUrl}/auth/signup`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name: name.trim(), email: email.trim(), password }),
  });
  const envelope = (await response.json()) as ApiEnvelope<{
    access_token: string;
    user: { user_id: string; email: string; name: string };
  }>;

  if (!response.ok || !envelope.ok) {
    throw new Error(envelope.error?.message || 'Could not create account.');
  }

  const claims = decodeJwtPayload(envelope.data.access_token);
  const expSec = Number(claims.exp || 0);
  const expiresAtMs = expSec > 0 ? expSec * 1000 : Date.now() + 12 * 3600 * 1000;

  const session: StoredSession = {
    accessToken: envelope.data.access_token,
    expiresAtMs,
    user: {
      user_id: envelope.data.user.user_id,
      email: envelope.data.user.email,
      name: envelope.data.user.name,
      isMock: true,
    },
  };
  saveFamilySession(session);
  return { needsConfirmation: false, session };
}

async function signUpWithCognito(
  name: string,
  email: string,
  password: string
): Promise<{ needsConfirmation: boolean; session?: StoredSession }> {
  if (!APP_CONFIG.userPoolClientId) {
    throw new Error('Amazon Cognito User Pool Client ID is not configured.');
  }
  const client = new CognitoIdentityProviderClient({ region: APP_CONFIG.awsRegion });
  const resp = await client.send(
    new SignUpCommand({
      ClientId: APP_CONFIG.userPoolClientId,
      Username: email.trim(),
      Password: password,
      UserAttributes: [
        { Name: 'email', Value: email.trim() },
        { Name: 'name', Value: name.trim() },
      ],
    })
  );
  if (resp.UserConfirmed) {
    const session = await loginWithCognito(email, password);
    return { needsConfirmation: false, session };
  }
  return { needsConfirmation: true };
}

export async function signInFamily(email: string, password: string): Promise<StoredSession> {
  if (APP_CONFIG.appMode === 'aws') {
    return loginWithCognito(email, password);
  }
  if (import.meta.env.DEV) {
    return loginWithLocalApi(email, password);
  }
  throw new Error(
    'Local authentication is disabled in production builds. Configure VITE_APP_MODE=aws and Amazon Cognito.'
  );
}

export async function signUpFamily(
  name: string,
  email: string,
  password: string
): Promise<{ needsConfirmation: boolean; session?: StoredSession }> {
  if (APP_CONFIG.appMode === 'aws') {
    return signUpWithCognito(name, email, password);
  }
  if (import.meta.env.DEV) {
    return signUpWithLocalApi(name, email, password);
  }
  throw new Error(
    'Local registration is disabled in production builds. Configure VITE_APP_MODE=aws and Amazon Cognito.'
  );
}

export async function confirmFamilySignUp(
  email: string,
  code: string,
  password: string
): Promise<StoredSession> {
  if (!APP_CONFIG.userPoolClientId) {
    throw new Error('Amazon Cognito User Pool Client ID is not configured.');
  }
  const client = new CognitoIdentityProviderClient({ region: APP_CONFIG.awsRegion });
  await client.send(
    new ConfirmSignUpCommand({
      ClientId: APP_CONFIG.userPoolClientId,
      Username: email.trim(),
      ConfirmationCode: code.trim(),
    })
  );
  return loginWithCognito(email, password);
}
