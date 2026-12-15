// Despliega TequioRegistry. Base Sepolia: RELAYER_PRIVATE_KEY (solo testnet) y BASE_SEPOLIA_RPC_URL en el entorno.
const fs = require("fs");
const path = require("path");
const { ethers, network } = require("hardhat");

async function main() {
  const [deployer] = await ethers.getSigners();
  const relayer = process.env.RELAYER_ADDRESS || deployer.address;
  const registry = await ethers.deployContract("TequioRegistry", [relayer]);
  await registry.waitForDeployment();
  const address = await registry.getAddress();
  const out = { network: network.name, chainId: Number(network.config.chainId || 31337), address, relayer,
    deployedAt: new Date().toISOString() };
  const file = path.join(__dirname, "..", "deployments", `${network.name}.json`);
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, JSON.stringify(out, null, 2) + "\n");
  console.log(JSON.stringify(out));
  if (network.name === "baseSepolia") console.log(`https://sepolia.basescan.org/address/${address}`);
}

main().catch((e) => { console.error(e); process.exitCode = 1; });
