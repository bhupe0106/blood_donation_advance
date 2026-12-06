"use client";

import { create } from "zustand";

import type { User } from "@/lib/types";

type AuthStatus = "loading" | "authenticated" | "guest";

interface AuthState {
  user: User | null;
  accessToken: string | null;
  status: AuthStatus;
  setAuth: (user: User, accessToken: string) => void;
  setUser: (user: User) => void;
  setAccessToken: (token: string) => void;
  setStatus: (status: AuthStatus) => void;
  clear: () => void;
}

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  accessToken: null,
  status: "loading",
  setAuth: (user, accessToken) => set({ user, accessToken, status: "authenticated" }),
  setUser: (user) => set({ user }),
  setAccessToken: (accessToken) => set({ accessToken }),
  setStatus: (status) => set({ status }),
  clear: () => set({ user: null, accessToken: null, status: "guest" }),
}));

export function useCurrentUser() {
  return useAuthStore((state) => state.user);
}

export function hasRole(user: User | null, ...roles: string[]): boolean {
  if (!user) return false;
  return user.roles.some((role) => roles.includes(role));
}

export function isStaff(user: User | null): boolean {
  return hasRole(user, "hospital_staff", "blood_bank_staff", "regional_admin", "super_admin");
}

export function isAdmin(user: User | null): boolean {
  return hasRole(user, "regional_admin", "super_admin");
}
