// Sample TypeScript file for testing the parser

import { useState, useEffect } from 'react';
import axios from 'axios';

interface User {
  id: string;
  name: string;
  email: string;
}

export class UserAPI {
  private baseUrl: string;

  constructor(baseUrl: string) {
    this.baseUrl = baseUrl;
  }

  async getUser(id: string): Promise<User> {
    const response = await axios.get(`${this.baseUrl}/users/${id}`);
    return response.data;
  }

  async deleteUser(id: string): Promise<void> {
    await axios.delete(`${this.baseUrl}/users/${id}`);
  }
}

export function formatUserName(user: User): string {
  return `${user.name} <${user.email}>`;
}

const validateId = (id: string): boolean => {
  return id.length > 0 && /^[a-zA-Z0-9]+$/.test(id);
};
