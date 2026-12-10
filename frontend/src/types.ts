export type Lang = "uz" | "ru" | "en";
export type Currency = "UZS" | "USD";
export type TxType = "kirim" | "chiqim";
export type Category = "food" | "transport" | "salary" | "sales" | "other";
export type Source = "voice" | "app" | "bot";

export const CATEGORIES: Category[] = ["food", "transport", "salary", "sales", "other"];

export interface User {
  id: number;
  first_name: string | null;
  username: string | null;
  language: Lang;
  currency: Currency;
  auto_save: boolean;
  onboarded: boolean;
  sheet_id: string | null;
  sheet_url: string | null;
  shared_sheet_url: string | null;
  sheets_enabled: boolean;
  service_account_email: string | null;
  ai_enabled: boolean;
}

export interface TxDraft {
  type: TxType;
  amount: number;
  currency: Currency;
  category: Category;
  description: string;
  occurred_at: string | null;
  source?: Source;
}

export interface Tx extends TxDraft {
  id: number;
  occurred_at: string;
  source: Source;
  synced: boolean;
}

export interface CurrencyTotals {
  balance: number;
  month_income: number;
  month_expense: number;
  total_income: number;
  total_expense: number;
}

export interface Summary {
  currency: Currency;
  balance: number;
  month_income: number;
  month_expense: number;
  by_currency: Record<string, CurrencyTotals>;
}

export interface ParseResponse {
  transcript: string;
  draft: TxDraft | null;
  saved: Tx | null;
}
