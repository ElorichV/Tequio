<?php
if ( ! defined( 'ABSPATH' ) ) {
    exit;
}

class WC_Gateway_Pey_CoDi extends WC_Payment_Gateway {
    public string $backend_url = '';
    public string $site_id = '';
    public string $wp_secret = '';
    public string $charge_mode = 'qr';

    public function __construct() {
        $this->id                 = 'pey_codi';
        $this->method_title       = 'CoDi Digital (Sin Comisiones)';
        $this->method_description = 'Recibe pagos bancarios instantaneos con CoDi via backend AWS CDK + Python + DynamoDB.';
        $this->has_fields         = false;
        $this->supports           = array( 'products' );

        $this->init_form_fields();
        $this->init_settings();

        $this->title       = $this->get_option( 'title', 'Pagar con CoDi (Transferencia instantanea)' );
        $this->description = $this->get_option( 'description', 'Escanea el codigo QR desde tu app bancaria o recibe notificacion Push sin comisiones.' );
        $this->backend_url = rtrim( (string) $this->get_option( 'backend_url', '' ), '/' );
        $this->site_id     = (string) $this->get_option( 'site_id', '' );
        $this->wp_secret   = (string) $this->get_option( 'wp_secret', '' );
        $this->charge_mode = (string) $this->get_option( 'charge_mode', 'qr' );

        add_action( 'woocommerce_update_options_payment_gateways_' . $this->id, array( $this, 'process_admin_options' ) );
        add_action( 'woocommerce_thankyou_' . $this->id, array( $this, 'render_thankyou_widget' ) );
    }

    public function init_form_fields() {
        $this->form_fields = array(
            'enabled' => array(
                'title'   => 'Activar / Desactivar',
                'type'    => 'checkbox',
                'label'   => 'Habilitar cobros CoDi en Checkout',
                'default' => 'yes',
            ),
            'title' => array(
                'title'   => 'Titulo en Checkout',
                'type'    => 'text',
                'default' => 'Pagar con CoDi (Sin comisiones)',
            ),
            'description' => array(
                'title'   => 'Descripcion',
                'type'    => 'textarea',
                'default' => 'Escanea el codigo QR CoDi en tu app bancaria. Confirmacion automatica en segundos.',
            ),
            'backend_url' => array(
                'title'       => 'URL de API Gateway (AWS CDK)',
                'type'        => 'text',
                'description' => 'Salida ApiUrl de PeyWordPressBountyStack (ej. https://xxxx.execute-api.us-east-1.amazonaws.com).',
            ),
            'site_id' => array(
                'title' => 'Site ID',
                'type'  => 'text',
            ),
            'wp_secret' => array(
                'title'       => 'Shared Secret HMAC',
                'type'        => 'password',
                'description' => 'Secreto entregado por POST /wp/v1/sites para firmar HMAC-SHA256.',
            ),
            'charge_mode' => array(
                'title'   => 'Modo de cobro',
                'type'    => 'select',
                'default' => 'qr',
                'options' => array(
                    'qr'           => 'QR CoDi en pagina de pedido',
                    'pn'           => 'Notificacion Push CoDi (10 digitos)',
                    'payment_link' => 'Redireccion a Payment Link',
                ),
            ),
        );
    }

    public function process_payment( $order_id ) {
        $order = wc_get_order( $order_id );
        if ( ! $order ) {
            return array( 'result' => 'failure' );
        }

        $amount_cents = (int) round( floatval( $order->get_total() ) * 100 );
        $payload = wp_json_encode( array(
            'orderId'     => (string) $order->get_id(),
            'orderKey'    => (string) $order->get_order_key(),
            'amountCents' => max( 1, $amount_cents ),
            'mode'        => $this->charge_mode,
            'concept'     => 'Pedido #' . $order->get_order_number(),
        ) );

        $ts  = (string) time();
        $sig = hash_hmac( 'sha256', $ts . '.' . $payload, $this->wp_secret );

        $resp = wp_remote_post( $this->backend_url . '/wp/v1/charges', array(
            'timeout' => 15,
            'headers' => array(
                'Content-Type'   => 'application/json',
                'X-WP-Site-Id'   => $this->site_id,
                'X-WP-Timestamp' => $ts,
                'X-WP-Signature' => $sig,
            ),
            'body' => $payload,
        ) );

        if ( is_wp_error( $resp ) || wp_remote_retrieve_response_code( $resp ) >= 400 ) {
            wc_add_notice( 'No se pudo generar el cobro CoDi. Intenta nuevamente.', 'error' );
            return array( 'result' => 'failure' );
        }

        $data = json_decode( wp_remote_retrieve_body( $resp ), true );
        $order->update_meta_data( '_pey_charge_id', $data['chargeId'] ?? '' );
        $order->update_meta_data( '_pey_codi_qr_id', $data['codiQrId'] ?? '' );
        $order->update_meta_data( '_pey_qr_string', $data['qrString'] ?? '' );
        $order->update_meta_data( '_pey_num_ref', $data['numRef'] ?? '' );
        $order->update_meta_data( '_pey_expires_at', $data['expiresAt'] ?? '' );
        $order->update_meta_data( '_pey_payment_link_url', $data['paymentLinkUrl'] ?? '' );
        $order->update_status( 'pending', 'Esperando confirmacion CoDi (numRef: ' . ( $data['numRef'] ?? '' ) . ').' );
        $order->save();

        WC()->cart->empty_cart();

        $redirect = $this->charge_mode === 'payment_link' && ! empty( $data['paymentLinkUrl'] )
            ? $data['paymentLinkUrl']
            : $this->get_return_url( $order );

        return array(
            'result'   => 'success',
            'redirect' => $redirect,
        );
    }

    public function render_thankyou_widget( $order_id ) {
        $order = wc_get_order( $order_id );
        if ( ! $order ) {
            return;
        }
        wp_enqueue_style( 'pey-codi-css', CODI_WP_PLUGIN_URL . 'assets/css/pey-codi.css', array(), '1.0.0' );
        wp_enqueue_script( 'pey-codi-checkout', CODI_WP_PLUGIN_URL . 'assets/js/pey-codi-checkout.js', array(), '1.0.0', true );

        $status_url = rest_url( 'pey-codi/v1/order-status/' . $order->get_id() ) . '?key=' . rawurlencode( $order->get_order_key() );
        $qr_string  = (string) $order->get_meta( '_pey_qr_string' );
        $num_ref    = (string) $order->get_meta( '_pey_num_ref' );
        ?>
        <div class="pey-codi-card" data-status-url="<?php echo esc_url( $status_url ); ?>" data-paid="<?php echo $order->is_paid() ? '1' : '0'; ?>">
            <h3>Pago con CoDi</h3>
            <p class="pey-codi-status"><?php echo $order->is_paid() ? 'Pago confirmado' : 'Esperando transferencia bancaria...'; ?></p>
            <?php if ( ! $order->is_paid() && $qr_string ) : ?>
                <p><strong>Referencia numerica:</strong> <code><?php echo esc_html( $num_ref ); ?></code></p>
                <div class="pey-codi-qr" data-qr="<?php echo esc_attr( $qr_string ); ?>"></div>
            <?php endif; ?>
        </div>
        <?php
    }
}
