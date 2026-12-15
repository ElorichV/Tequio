<?php
/**
 * Plugin Name: Pasarela Digital CoDi para WooCommerce
 * Description: Cobros instantaneos CoDi sin comisiones en WooCommerce (Checkout Clasico, Checkout Blocks, HPOS) y WordPress ([pey_codi_pay]) con backend serverless AWS.
 * Version: 1.0.0
 * Author: Axel Linares - Hackaton Mexico 2026
 * Requires at least: 6.2
 * Requires PHP: 8.0
 * Text Domain: codi-wc-gateway
 */

if ( ! defined( 'ABSPATH' ) ) {
    exit;
}

define( 'CODI_WP_PLUGIN_FILE', __FILE__ );
define( 'CODI_WP_PLUGIN_DIR', plugin_dir_path( __FILE__ ) );
define( 'CODI_WP_PLUGIN_URL', plugin_dir_url( __FILE__ ) );

// Compatibilidad HPOS (High-Performance Order Storage)
add_action( 'before_woocommerce_init', function () {
    if ( class_exists( \Automattic\WooCommerce\Utilities\FeaturesUtil::class ) ) {
        \Automattic\WooCommerce\Utilities\FeaturesUtil::declare_compatibility( 'custom_order_tables', __FILE__, true );
    }
} );

add_action( 'plugins_loaded', function () {
    require_once CODI_WP_PLUGIN_DIR . 'includes/class-pey-codi-rest.php';
    require_once CODI_WP_PLUGIN_DIR . 'includes/class-pey-codi-shortcode.php';

    Pey_CoDi_REST::init();
    Pey_CoDi_Shortcode::init();

    if ( class_exists( 'WC_Payment_Gateway' ) ) {
        require_once CODI_WP_PLUGIN_DIR . 'includes/class-wc-gateway-pey-codi.php';
        add_filter( 'woocommerce_payment_gateways', function ( $gateways ) {
            $gateways[] = 'WC_Gateway_Pey_CoDi';
            return $gateways;
        } );
    }
} );

// Registro de Checkout Blocks
add_action( 'woocommerce_blocks_loaded', function () {
    if ( class_exists( 'Automattic\WooCommerce\Blocks\Payments\Integrations\AbstractPaymentMethodType' ) ) {
        require_once CODI_WP_PLUGIN_DIR . 'includes/class-wc-pey-codi-blocks.php';
        add_action( 'woocommerce_blocks_payment_method_type_registration', function ( $registry ) {
            $registry->register( new WC_Pey_CoDi_Blocks_Support() );
        } );
    }
} );
