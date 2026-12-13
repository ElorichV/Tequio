// Evento de canal (07 §3.3): CloudEvents 1.0 firmado con Standard Webhooks.
// Contrato abierto: los bounties lo emiten como "reenvío genérico", sin importar este paquete.

export type ChannelEventType =
  | "com.tequio.channel.payment.confirmed"
  | "com.tequio.channel.payment.overpayment_detected"
  | "com.tequio.channel.order.refunded_manually";

export interface ChannelPaymentData {
  channel: "WORDPRESS" | "SHOPIFY";
  /** "sha256:<hex>" del número de orden con sal del canal. */
  externalOrderRef: string;
  amountCents: number;
  currency: "MXN";
  peyTransactionId: string;
  codiQrId: string | null;
  paidAt: string;
  isOverpayment: boolean;
}

export interface ChannelCloudEvent {
  specversion: "1.0";
  type: ChannelEventType;
  source: string;
  id: string;
  time: string;
  datacontenttype: "application/json";
  data: ChannelPaymentData;
}
