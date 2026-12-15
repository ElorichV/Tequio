package mx.tequio.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.viewModels
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.List
import androidx.compose.material.icons.filled.AccountBox
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.ShoppingCart
import androidx.compose.material3.Icon
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.NavigationBarItemDefaults
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import mx.tequio.app.network.WsConnectionState
import mx.tequio.app.ui.components.FeedbackBanner
import mx.tequio.app.ui.components.ServerConfigDialog
import mx.tequio.app.ui.components.StatusPill
import mx.tequio.app.ui.screens.AccountsScreen
import mx.tequio.app.ui.screens.AuthScreen
import mx.tequio.app.ui.screens.ChargeScreen
import mx.tequio.app.ui.screens.DeliverScreen
import mx.tequio.app.ui.screens.LedgerScreen
import mx.tequio.app.ui.theme.TequioColors
import mx.tequio.app.ui.theme.TequioTheme

class MainActivity : ComponentActivity() {
    private val vm: TequioViewModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            TequioTheme {
                TequioAppRoot(vm)
            }
        }
    }
}

@Composable
private fun TequioAppRoot(vm: TequioViewModel) {
    val ui by vm.ui.collectAsState()
    var showServerDialog by remember { mutableStateOf(false) }

    if (!ui.isAuthenticated) {
        Surface(modifier = Modifier.fillMaxSize(), color = TequioColors.Papel) {
            AuthScreen(
                ui = ui,
                onLogin = vm::login,
                onPair = vm::pairWithCode,
                onOpenServerConfig = { showServerDialog = true },
                onDismissFeedback = vm::clearMessages
            )
        }
    } else {
        Scaffold(
            containerColor = TequioColors.Papel,
            topBar = {
                TopStatusBar(
                    displayName = ui.me?.account?.displayName ?: "Tequio",
                    serverMode = ui.serverMode,
                    wsState = ui.wsState,
                    onServerClick = { showServerDialog = true }
                )
            },
            bottomBar = {
                NavigationBar(containerColor = TequioColors.Superficie) {
                    val items = listOf(
                        MainTab.CHARGE to Icons.Filled.ShoppingCart,
                        MainTab.DELIVER to Icons.Filled.CheckCircle,
                        MainTab.LEDGER to Icons.AutoMirrored.Filled.List,
                        MainTab.ACCOUNTS to Icons.Filled.AccountBox
                    )
                    items.forEach { (tab, icon) ->
                        NavigationBarItem(
                            selected = ui.currentTab == tab,
                            onClick = { vm.selectTab(tab) },
                            icon = { Icon(icon, contentDescription = tab.label) },
                            label = { Text(tab.label, fontWeight = FontWeight.SemiBold) },
                            colors = NavigationBarItemDefaults.colors(
                                selectedIconColor = TequioColors.Nopal,
                                selectedTextColor = TequioColors.Nopal,
                                indicatorColor = TequioColors.NopalSuave
                            )
                        )
                    }
                }
            }
        ) { innerPadding ->
            Column(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(innerPadding)
            ) {
                if (ui.errorMessage != null || ui.infoMessage != null) {
                    Box(modifier = Modifier.padding(horizontal = 16.dp, vertical = 8.dp)) {
                        FeedbackBanner(ui.errorMessage, ui.infoMessage, vm::clearMessages)
                    }
                }
                when (ui.currentTab) {
                    MainTab.CHARGE -> ChargeScreen(
                        ui = ui,
                        onCreateSale = vm::createSale,
                        onSimulatePayment = vm::simulateActivePayment,
                        onRefreshSale = vm::refreshActiveSale,
                        onNewSale = vm::clearActiveSale
                    )
                    MainTab.DELIVER -> DeliverScreen(
                        ui = ui,
                        onDeliver = vm::deliverSale,
                        onRefresh = vm::refreshSales
                    )
                    MainTab.LEDGER -> LedgerScreen(
                        ui = ui,
                        onAddCash = vm::addCash,
                        onRefresh = vm::refreshLedger
                    )
                    MainTab.ACCOUNTS -> AccountsScreen(
                        ui = ui,
                        onRefresh = vm::refreshAccountsAndChannels,
                        onToggleTts = vm::toggleTts,
                        onOpenServerConfig = { showServerDialog = true },
                        onLogout = vm::logout
                    )
                }
            }
        }
    }

    if (showServerDialog) {
        ServerConfigDialog(
            currentApiUrl = ui.apiBaseUrl,
            currentWsUrl = ui.wsOverrideUrl,
            onDismiss = { showServerDialog = false },
            onSave = { apiUrl, wsUrl ->
                showServerDialog = false
                vm.updateServerConfig(apiUrl, wsUrl)
            }
        )
    }
}

@Composable
private fun TopStatusBar(
    displayName: String,
    serverMode: String,
    wsState: WsConnectionState,
    onServerClick: () -> Unit
) {
    Surface(color = TequioColors.Superficie, shadowElevation = 1.dp) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 16.dp, vertical = 10.dp),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                modifier = Modifier.weight(1f)
            ) {
                val dotColor = when (wsState) {
                    WsConnectionState.CONNECTED -> TequioColors.Nopal
                    WsConnectionState.CONNECTING -> TequioColors.Maiz
                    WsConnectionState.DISCONNECTED -> TequioColors.Error
                }
                Box(
                    modifier = Modifier
                        .size(10.dp)
                        .background(dotColor, CircleShape)
                )
                Text(displayName, fontWeight = FontWeight.Bold, fontSize = 16.sp, color = TequioColors.Carbon)
            }
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(6.dp)
            ) {
                if (serverMode == "mock") {
                    StatusPill("SIMULADO", TequioColors.AmbarFondo, TequioColors.AmbarTexto)
                }
                TextButton(onClick = onServerClick) {
                    Text("URL", color = TequioColors.Rosa, fontWeight = FontWeight.Bold, fontSize = 13.sp)
                }
            }
        }
    }
}
