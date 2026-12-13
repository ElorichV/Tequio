<?php
use Automattic\WooCommerce\Blocks\Payments\Integrations\AbstractPaymentMethodType;

if ( ! defined( 'ABSPATH' ) ) {
    exit;
}

final class WC_Pey_CoDi_Blocks_Support extends AbstractPaymentMethodType {
    protected $name = 'pey_codi';
    private array $settings_cache = array();

    public function initialize() {
        $this->settings_cache = get_option( 'woocommerce_pey_codi_settings', array() );
    }

    public function is_active() {
        return ( $this->settings_cache['enabled'] ?? 'no' ) === 'yes';
    }

    public function get_payment_method_script_handles() {
        wp_register_script(
            'pey-codi-blocks',
            CODI_WP_PLUGIN_URL . 'assets/js/pey-codi-blocks.js',
            array( 'wc-blocks-registry', 'wc-settings', 'wp-element', 'wp-html-entities' ),
            '1.0.0',
            true
        );
        return array( 'pey-codi-blocks' );
    }

    public function get_payment_method_data() {
        return array(
            'title'       => $this->settings_cache['title'] ?? 'Pagar con CoDi (Sin comisiones)',
            'description' => $this->settings_cache['description'] ?? 'Pago bancario instantaneo con CoDi.',
            'supports'    => array( 'products' ),
        );
    }
}
