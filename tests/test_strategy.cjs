const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

const elements = new Map();

const context = {
    HTMLElement: class {},
    customElements: {
        get: key => elements.get(key),
        define: (key, value) => elements.set(key, value),
    },
    window: {},
};

vm.createContext(context);

const source = fs.readFileSync(
    "custom_components/ck_bitcoin_node_monitor/strategy.js",
    "utf8"
);

vm.runInContext(source, context);
vm.runInContext(source, context);

assert.equal(
    context.window.customStrategies.length,
    1
);

const strategy = elements.get(
    "ll-strategy-dashboard-bitcoin-node-monitor-intelligence"
);

assert.ok(strategy);

(async () => {
    const result = await strategy.generate({}, {
        callWS: async message => {
            assert.equal(
                message.type,
                "ck_bitcoin_node_monitor/dashboard"
            );
            return {views: []};
        },
    });

    assert.equal(result.views.length, 0);

    await assert.rejects(
        strategy.generate({}, {
            callWS: async () => {
                throw new Error("not_loaded");
            },
        })
    );

    console.log("PASS: Native strategy validation");
})().catch(error => {
    console.error(error);
    process.exitCode = 1;
});
