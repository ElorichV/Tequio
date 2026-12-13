import {
  reactExtension,
  Banner,
  BlockStack,
  Button,
  Text,
  useOrder,
} from "@shopify/ui-extensions-react/checkout";

// No requiere network_access: el cobro se crea en orders/create y enlaza al CloudFront propio (/pagar/shopify/).
export default reactExtension("purchase.thank-you.block.render", () => <CoDiThankYou />);

function CoDiThankYou() {
  const order = useOrder();
  const orderName = order?.name || "";
  const payUrl = `https://REPLACE_WITH_CLOUDFRONT_DOMAIN/pagar/shopify/?order=${encodeURIComponent(orderName)}`;

  return (
    <Banner title="Completa tu pago con CoDi (Sin comisiones)" status="info">
      <BlockStack spacing="tight">
        <Text>
          Tu pedido {orderName} esta listo. Abre la pantalla segura de pago para escanear el QR o recibir notificacion Push en tu app bancaria.
        </Text>
        <Button to={payUrl}>Abrir QR CoDi</Button>
      </BlockStack>
    </Banner>
  );
}
