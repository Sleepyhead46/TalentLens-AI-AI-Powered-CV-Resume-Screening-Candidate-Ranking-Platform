import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { AuthProvider } from '@/hooks/useAuth';
import { LoginPage } from '@/pages/LoginPage';

describe('LoginPage', () => {
  it('renders sign in heading and email/password inputs', () => {
    render(
      <MemoryRouter>
        <AuthProvider>
          <LoginPage />
        </AuthProvider>
      </MemoryRouter>
    );
    expect(screen.getByText(/Sign in to TalentLens AI/i)).toBeDefined();
    expect(screen.getByPlaceholderText('recruiter@company.com')).toBeDefined();
  });
});
