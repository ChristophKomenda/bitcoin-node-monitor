// Native Lovelace strategy. No persistent dashboard writes.
(() => {
    const tag = "ll-strategy-dashboard-bitcoin-node-monitor-intelligence";

    class BitcoinIntelligenceStrategy extends HTMLElement {
        static registryDependencies = ["entities", "devices"];
        static noEditor = true;

        static getCreateSuggestions() {
            return {
                title: "Remote Node Intelligence",
                icon: "mdi:bitcoin",
            };
        }

        static async generate(config, hass) {
            return await hass.callWS({
                type: "ck_bitcoin_node_monitor/dashboard",
            });
        }
    }

    if (!customElements.get(tag)) {
        customElements.define(
            tag,
            BitcoinIntelligenceStrategy
        );
    }

    window.customStrategies ||= [];

    if (!window.customStrategies.some(
        item => item.type === "bitcoin-node-monitor-intelligence"
    )) {
        window.customStrategies.push({
            type: "bitcoin-node-monitor-intelligence",
            strategyType: "dashboard",
            name: "Remote Node Intelligence",
            description:
                "See. Understand. Act. Bitcoin Node Intelligence.",
            documentationURL: "https://github.com/ChristophKomenda/bitcoin-node-monitor",
        });
    }
})();
