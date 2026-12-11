import { apiRequest } from './apiClient';
import type {
  AuthResponse,
  LoginPayload,
  RegisterPayload,
  User,
  UserUpdatePayload,
} from '../types';

export const authService = {
  register(payload: RegisterPayload): Promise<AuthResponse> {
    return apiRequest<AuthResponse>('/auth/register', {
      method: 'POST',
      body: payload,
      skipAuthRedirect: true,
    });
  },

  login(payload: LoginPayload): Promise<AuthResponse> {
    return apiRequest<AuthResponse>('/auth/login', {
      method: 'POST',
      body: payload,
      skipAuthRedirect: true,
    });
  },

  getMe(signal?: AbortSignal): Promise<User> {
    return apiRequest<User>('/users/me', { signal });
  },

  updateMe(payload: UserUpdatePayload): Promise<User> {
    return apiRequest<User>('/users/me', {
      method: 'PATCH',
      body: payload,
    });
  },

  deleteMe(): Promise<void> {
    return apiRequest<void>('/users/me', {
      method: 'DELETE',
    });
  },
};
