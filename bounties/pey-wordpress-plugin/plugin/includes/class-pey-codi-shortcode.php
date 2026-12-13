<?php
if ( ! defined( 'ABSPATH' ) ) {
    exit;
}

class Pey_CoDi_Shortcode {
    public static function init() {
        add_shortcode( 'pey_codi_pay', array( __CLASS__, 'render' ) );
    }

    public static function render( $atts ) {
        $atts = shortcode_atts( array(
            'amount'  => '0.01',
            'concept' => 'Pago CoDi',
            'mode'    => 'qr',
        ), $atts, 'pey_codi_pay' );

        return sprintf(
            '<div class="pey-codi-card"><strong>Cobro CoDi ($%s MXN)</strong><p>%s</p><small>Modo: %s · Listo para sitios WordPress sin WooCommerce.</small></div>',
            esc_html( $atts['amount'] ),
            esc_html( $atts['concept'] ),
            esc_html( $atts['mode'] )
        );
    }
}
