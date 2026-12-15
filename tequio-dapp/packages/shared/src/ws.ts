// WebSocket: wss://<ws-domain>/prod?ticket=<ticket>  (local: ws://localhost:8001/?ticket=...)
// El ticket se pide con POST /api/auth/ws-ticket, dura 60 s y es de un solo uso.
import type {
  BankAccount,
  ChannelInfo,
  LedgerSummary,
  OverpaymentAlert,
  PeyMode,
  Sale,
} from "./domain";

export type WsEventType =
  | "sale.created"
  | "sale.paid"
  | "sale.overpayment"
  | "sale.expired"
  | "receipt.anchored"
  | "sale.delivered"
  | "delivery.anchored"
  | "ledger.updated"
  | "channel.sale.paid"
  | "channel.sale.overpayment"
  | "bank_account.updated"
  | "channel.connected"
  | "session.revoked";

export interface WsPayloadMap {
  "sale.created": Sale;
  "sale.paid": Sale;
  "sale.overpayment": OverpaymentAlert;
  "sale.expired": Sale;
  "receipt.anchored": Sale;
  "sale.delivered": Sale;
  "delivery.anchored": Sale;
  "ledger.updated": Pick<LedgerSummary, "merchantId" | "date">;
  "channel.sale.paid": Sale;
  "channel.sale.overpayment": OverpaymentAlert;
  "bank_account.updated": BankAccount;
  "channel.connected": ChannelInfo;
  "session.revoked": { reason: string };
}

export interface WsEnvelope<T extends WsEventType = WsEventType> {
  type: T;
  merchantId: string;
  ts: number;
  mode: PeyMode;
  payload: WsPayloadMap[T];
}

export type WsClientMessage = { action: "ping" };
export type WsServerPong = { type: "pong"; ts: number };
