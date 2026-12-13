// Contratos REST de La Base. Rutas: backend/routes.json.
import type {
  AccountProfile,
  BankAccount,
  CashEntry,
  ChannelInfo,
  Role,
  Sale,
  SaleMethod,
} from "./domain";

export interface CreateAccountRequest {
  displayName: string;
  businessKeyword: string;
  loginHandle: string;
  pin: string;
  entityType: "PERSON" | "BUSINESS";
}
export interface CreateAccountResponse {
  accountId: string;
  userId: string;
  sessionToken: string;
  role: "OWNER";
}

export interface LoginRequest {
  loginHandle: string;
  pin: string;
}
export interface LoginResponse {
  sessionToken: string;
  expiresAt: number;
  accounts: { accountId: string; role: Role }[];
}

export interface PairStartRequest {
  role?: "CASHIER" | "AUDITOR";
}
export interface PairStartResponse {
  pairCode: string;
  expiresAt: number;
}
export interface PairCompleteRequest {
  pairCode: string;
  deviceName?: string;
}
export interface PairCompleteResponse {
  sessionToken: string;
  accountId: string;
  role: Role;
}

export interface WsTicketResponse {
  ticket: string;
  expiresAt: number;
}

export interface MeResponse {
  userId: string;
  accountId: string;
  role: Role;
  account: AccountProfile;
}

export interface CreateSaleRequest {
  /** Opcional: si se manda, debe coincidir con la cuenta de la sesión. */
  merchantId?: string;
  amountCents: number;
  concept: string;
  method: SaleMethod;
  phoneNumber?: string | null;
  bankAccountId?: string | null;
  /** Por defecto true: al pagar se genera un código de entrega de 6 dígitos. */
  requireOtp?: boolean;
}
export type CreateSaleResponse = Sale;
export type GetSaleResponse = Sale;

export interface DeliverRequest {
  otp: string;
}
export type DeliverResponse = Sale;

export interface CashRequest {
  merchantId?: string;
  amountCents: number;
  note: string;
  type: "CASH_IN" | "CASH_OUT";
}
export type CashResponse = CashEntry;

export interface SimulatePaymentRequest {
  saleId: string;
  duplicate?: boolean;
  /** Monto distinto del esperado, para probar AMOUNT_MISMATCH. */
  amountCents?: number;
}

export interface RegisterBankAccountRequest {
  alias: string;
  name: string;
  clabe: string;
  entity: "PERSON" | "BUSINESS";
  taxId?: string;
  ownershipDeclared: true;
}
export type ListBankAccountsResponse = BankAccount[];

export interface PutPeyCredentialsRequest {
  apiKey: string;
  webhookSecret?: string;
}
export interface PutPeyCredentialsResponse {
  status: "MISSING" | "KEY_ONLY" | "READY";
  apiKeyLast4: string;
}

export interface CreateChannelRequest {
  type: "WORDPRESS" | "SHOPIFY";
  displayName: string;
  /** p. ej. "wordpress://tienda.example.mx" o "shopify://tienda.myshopify.com" */
  source: string;
}
export interface CreateChannelResponse extends ChannelInfo {
  ingestUrl: string;
  /** Se muestra una sola vez. */
  ingestSecret: string;
}
export type ListChannelsResponse = ChannelInfo[];

export interface PublicStatsResponse {
  merchantId: string;
  displayName: string;
  chainId: 84532;
  registryAddress: string | null;
  onchainReceipts: number | null;
  onchainDeliveries: number | null;
  mode: "mock" | "live";
}

export const ROUTES = {
  createAccount: "POST /api/accounts",
  login: "POST /api/auth/login",
  logout: "POST /api/auth/logout",
  pairStart: "POST /api/auth/pair/start",
  pairComplete: "POST /api/auth/pair/complete",
  wsTicket: "POST /api/auth/ws-ticket",
  me: "GET /api/me",
  health: "GET /api/health",
  publicStats: "GET /api/public/stats",
  listBankAccounts: "GET /api/bank-accounts",
  registerBankAccount: "POST /api/bank-accounts",
  refreshBankAccount: "POST /api/bank-accounts/{id}/refresh",
  putPeyCredentials: "PUT /api/credentials/pey",
  getPeyCredentials: "GET /api/credentials/pey",
  listChannels: "GET /api/channels",
  createChannel: "POST /api/channels",
  channelIngest: "POST /api/channels/ingest/{channelId}",
  createSale: "POST /api/sales",
  listSales: "GET /api/sales",
  getSale: "GET /api/sales/{saleId}",
  deliverSale: "POST /api/sales/{saleId}/deliver",
  cash: "POST /api/ledger/cash",
  ledgerSummary: "GET /api/ledger/summary",
  ledgerAlerts: "GET /api/ledger/alerts",
  webhookPey: "POST /api/webhooks/pey",
  webhookPeyAccount: "POST /api/webhooks/pey/{accountId}",
  simulatePayment: "POST /api/demo/simulate-payment",
} as const;
