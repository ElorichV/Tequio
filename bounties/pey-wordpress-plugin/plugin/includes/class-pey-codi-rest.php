<?php
if ( ! defined( 'ABSPATH' ) ) {
    exit;
}

class Pey_CoDi_REST {
    public static function init() {
        add_action( 'rest_api_init', function () {
            register_rest_route( 'pey-codi/v1', '/webhook', array(
                'methods'             => 'POST',
                'callback'            => array( __CLASS__, 'handle_webhook' ),
                'permission_callback' => '__return_true',
            ) );
            register_rest_route( 'pey-codi/v1', '/order-status/(?P<id>\d+)', array(
                'methods'             => 'GET',
                'callback'            => array( __CLASS__, 'handle_order_status' ),
                'permission_callback' => '__return_true',
            ) );
        } );
    }

    public static function handle_webhook( WP_REST_Request $request ) {
        $settings = get_option( 'woocommerce_pey_codi_settings', array() );
        $secret   = (string) ( $settings['wp_secret'] ?? '' );
        $ts       = (string) $request->get_header( 'x-wp-timestamp' );
        $sig      = (string) $request->get_header( 'x-wp-signature' );
        $raw      = $request->get_body();

        if ( ! $secret || ! $ts || abs( time() - intval( $ts ) ) > 300 ) {
            return new WP_REST_Response( array( 'error' => 'UNAUTHORIZED' ), 401 );
        }
        $expected = hash_hmac( 'sha256', $ts . '.' . $raw, $secret );
        if ( ! hash_equals( $expected, strtolower( $sig ) ) ) {
            return new WP_REST_Response( array( 'error' => 'INVALID_SIGNATURE' ), 401 );
        }

        $data     = json_decode( $raw, true ) ?: array();
        $order_id = intval( $data['orderId'] ?? 0 );
        $order    = wc_get_order( $order_id );
        if ( ! $order ) {
            return new WP_REST_Response( array( 'error' => 'ORDER_NOT_FOUND' ), 404 );
        }

        $event = $data['event'] ?? '';
        $tx_id = sanitize_text_field( $data['transactionId'] ?? '' );
        $trk   = sanitize_text_field( $data['trackingKey'] ?? '' );

        if ( $event === 'charge.overpayment' ) {
            $order->add_order_note( sprintf(
                'ALERTA CoDi: Se recibio un pago adicional sobre el mismo QR (tx: %s, clave rastreo: %s). Revisar para devolucion manual.',
                $tx_id,
                $trk
            ) );
            $order->save();
            return new WP_REST_Response( array( 'ok' => true, 'overpaymentNoted' => true ), 200 );
        }

        if ( $event === 'charge.paid' && ! $order->is_paid() ) {
            $folio         = sanitize_text_field( $data['ticketFolio'] ?? '' );
            $ticket_url    = sanitize_text_field( $data['ticketUrl'] ?? '' );
            $fiscal_status = sanitize_text_field( $data['fiscalStatus'] ?? 'PUBLICO_EN_GENERAL' );

            $order->update_meta_data( '_tequio_transaction_id', $tx_id );
            if ( $folio ) {
                $order->update_meta_data( '_tequio_ticket_folio', $folio );
            }
            if ( $ticket_url ) {
                $order->update_meta_data( '_tequio_ticket_url', $ticket_url );
            }
            $order->update_meta_data( '_tequio_fiscal_status', $fiscal_status );

            $order->payment_complete( $tx_id );
            $order->add_order_note( sprintf( 'Pago CoDi confirmado (tx: %s, clave rastreo: %s, ticket: %s).', $tx_id, $trk, $folio ) );
            $order->save();
        }

        return new WP_REST_Response( array( 'ok' => true ), 200 );
    }

    public static function handle_order_status( WP_REST_Request $request ) {
        $order = wc_get_order( intval( $request['id'] ) );
        $key   = sanitize_text_field( (string) $request->get_param( 'key' ) );
        if ( ! $order || ! hash_equals( (string) $order->get_order_key(), $key ) ) {
            return new WP_REST_Response( array( 'error' => 'FORBIDDEN' ), 403 );
        }
        return new WP_REST_Response( array(
            'orderId' => $order->get_id(),
            'status'  => $order->get_status(),
            'isPaid'  => $order->is_paid(),
        ), 200 );
    }
}
