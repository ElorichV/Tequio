// Contratos congelados de Tequio (docs/research/05 + 07 §4).
// Cambiar un tipo aquí exige actualizar schemas/*.json y las pruebas del backend.

export type PeyMode = "mock" | "live";

export type Role = "OWNER" | "CASHIER" | "AUDITOR";

export type Channel = "POS" | "WORDPRESS" | "SHOPIFY";

export type SaleMethod = "CODI_QR" | "CODI_PN";

export type SaleStatus =
  | "PENDING"
  | "PAID"
  | "PAID_LATE"
  | "AMOUNT_MISMATCH"
  | "EXPIRED"
  | "DELIVERED"
  | "FAILED";

export type CodiStatus = "PENDING" | "PROCESSING" | "ACTIVE" | "ERROR";

export type OnchainStatus = "NONE" | "PENDING_RELAY" | "ANCHORED" | "FAILED" | "SKIPPED_SIMULATED";

export interface OnchainInfo {
  status: OnchainStatus;
  chainId: 84532;
  saleHash: string | null;
  receiptTxHash: string | null;
  deliveryTxHash: string | null;
  explorerUrl: string | null;
  deliveryExplorerUrl: string | null;
}

export interface Sale {
  saleId: string;
  merchantId: string;
  channel: Channel;
  status: SaleStatus;
  method: SaleMethod;
  amountCents: number;
  amountMxn: number;
  concept: string;
  numRef: string;
  codiQrId: string | null;
  qrString: string | null;
  /** data URL PNG devuelto por pey con generateImage=true; null en modo mock. */
  qrImage: string | null;
  expiresAt: number;
  requireOtp: boolean;
  mode: PeyMode;
  simulated: boolean;
  createdAt: string;
  peyTransactionId: string | null;
  trackingKey: string | null;
  paidAt: string | null;
  /** Solo se devuelve cuando la venta ya está pagada. */
  deliveryOtp: string | null;
  deliveredAt: string | null;
  overpaymentCount: number;
  onchain: OnchainInfo;
}

export interface OverpaymentAlert {
  saleId: string;
  merchantId: string;
  channel: Channel;
  peyTransactionId: string;
  amountCents: number;
  trackingKey: string | null;
  reason: "OVERPAYMENT" | "AMOUNT_MISMATCH" | "PAID_LATE";
}

export interface CashEntry {
  entryId: string;
  merchantId: string;
  type: "CASH_IN" | "CASH_OUT";
  amountCents: number;
  note: string;
  createdAt: string;
  createdBy: string;
}

export interface ChannelTotals {
  codiCents: number;
  count: number;
}

export interface LedgerItem {
  kind: "SALE" | "CASH";
  id: string;
  channel: Channel | "CASH";
  status: SaleStatus | "CASH_IN" | "CASH_OUT";
  amountCents: number;
  label: string;
  at: string;
}

export interface LedgerSummary {
  merchantId: string;
  date: string;
  codiTotalCents: number;
  cashInCents: number;
  cashOutCents: number;
  netTotalCents: number;
  verifiedCodiCount: number;
  deliveredCount: number;
  monthlyDigitalCents: number;
  /** Obsoleto (07 §4.1). Se mantiene por compatibilidad; usar nivel2Bis. */
  nivel2BisCapCents: number;
  byChannel: {
    POS: ChannelTotals;
    WORDPRESS: ChannelTotals;
    SHOPIFY: ChannelTotals;
    CASH: { inCents: number; outCents: number };
  };
  nivel2Bis: {
    monthDigitalCents: number;
    capDigitalUdis: 12000;
    capTotalUdis: 15000;
    udiValueMxn: number | null;
  };
  reputation: {
    merchantIdHash: string;
    onchainReceipts: number;
    onchainDeliveries: number;
  };
  /** Pagos simulados en modo live: nunca suman a la libreta real. */
  simulatedCents?: number;
  recentItems: LedgerItem[];
}

export interface BankAccount {
  bankAccountId: string;
  alias: string;
  clabeLast4: string;
  codiStatus: CodiStatus;
  isDefault: boolean;
}

export interface ChannelInfo {
  channelId: string;
  type: Channel;
  displayName: string;
  source: string;
  status: "ACTIVE" | "DISABLED";
  lastEventAt: string | null;
}

export interface AccountProfile {
  accountId: string;
  displayName: string;
  businessKeyword: string;
  entityType: "PERSON" | "BUSINESS";
  demoPolicy: { maxAmountCents: number } | null;
  showPublicStats: boolean;
}

export interface ApiError {
  error: string;
  message?: string;
}
