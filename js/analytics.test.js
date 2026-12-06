/* Teste do carregador de analytics (js/analytics.js) — sem dependências.
   Roda com o Node puro, sem npm nem jsdom:
       node js/analytics.test.js
   Cobre o mesmo comportamento testado no meu-portfolio
   (tests/analytics.test.js): desligado por padrão, Plausible e Umami
   válidos, e os casos inválidos (HTTP, siteId vazio, provedor
   desconhecido, URL javascript:). */
'use strict';

const assert = require('node:assert/strict');
const { CONFIG, isValidConfig, scriptAttributes, init } = require('./analytics.js');

const VALIDO_PLAUSIBLE = {
    enabled: true,
    provider: 'plausible',
    scriptUrl: 'https://analytics.exemplo.com/js/script.js',
    siteId: 'talentpulse.exemplo.com'
};
const VALIDO_UMAMI = {
    enabled: true,
    provider: 'umami',
    scriptUrl: 'https://analytics.exemplo.com/script.js',
    siteId: '11111111-2222-3333-4444-555555555555'
};

function documentoFalso() {
    const injetados = [];
    const head = { appendChild: (el) => injetados.push(el) };
    const doc = {
        head,
        createElement: () => {
            const attrs = {};
            return {
                setAttribute: (k, v) => { attrs[k] = v; },
                getAttribute: (k) => attrs[k]
            };
        }
    };
    return { doc, injetados };
}

let total = 0;
function verifica(nome, fn) {
    total += 1;
    fn();
    console.log(`ok ${total} - ${nome}`);
}

// Desligado por padrão: a config do arquivo é inerte.
verifica('CONFIG padrão tem enabled: false', () => {
    assert.equal(CONFIG.enabled, false);
    assert.equal(isValidConfig(CONFIG), false);
    assert.equal(scriptAttributes(CONFIG), null);
});

// Provedores válidos passam.
verifica('Plausible válido é aceito', () => {
    assert.equal(isValidConfig(VALIDO_PLAUSIBLE), true);
    assert.deepEqual(scriptAttributes(VALIDO_PLAUSIBLE), {
        src: 'https://analytics.exemplo.com/js/script.js',
        'data-domain': 'talentpulse.exemplo.com'
    });
});
verifica('Umami válido é aceito', () => {
    assert.equal(isValidConfig(VALIDO_UMAMI), true);
    assert.deepEqual(scriptAttributes(VALIDO_UMAMI), {
        src: 'https://analytics.exemplo.com/script.js',
        'data-website-id': '11111111-2222-3333-4444-555555555555'
    });
});

// Casos inválidos não carregam nada.
verifica('HTTP é rejeitado', () => {
    assert.equal(isValidConfig({ ...VALIDO_PLAUSIBLE, scriptUrl: 'http://analytics.exemplo.com/js/script.js' }), false);
});
verifica('URL javascript: é rejeitada', () => {
    assert.equal(isValidConfig({ ...VALIDO_PLAUSIBLE, scriptUrl: 'javascript:alert(1)' }), false);
});
verifica('siteId vazio é rejeitado', () => {
    assert.equal(isValidConfig({ ...VALIDO_PLAUSIBLE, siteId: '   ' }), false);
});
verifica('siteId com espaço/aspas é rejeitado', () => {
    assert.equal(isValidConfig({ ...VALIDO_PLAUSIBLE, siteId: 'a b' }), false);
    assert.equal(isValidConfig({ ...VALIDO_PLAUSIBLE, siteId: 'a"b' }), false);
});
verifica('provedor desconhecido é rejeitado', () => {
    assert.equal(isValidConfig({ ...VALIDO_PLAUSIBLE, provider: 'google-analytics' }), false);
});
verifica('enabled: false com o resto válido não carrega', () => {
    assert.equal(isValidConfig({ ...VALIDO_PLAUSIBLE, enabled: false }), false);
});

// init() injeta só com config válida.
verifica('init injeta o script com config válida', () => {
    const { doc, injetados } = documentoFalso();
    assert.equal(init(doc, VALIDO_PLAUSIBLE), true);
    assert.equal(injetados.length, 1);
    assert.equal(injetados[0].getAttribute('src'), 'https://analytics.exemplo.com/js/script.js');
    assert.equal(injetados[0].getAttribute('data-domain'), 'talentpulse.exemplo.com');
});
verifica('init não injeta nada com config inválida', () => {
    const { doc, injetados } = documentoFalso();
    assert.equal(init(doc, CONFIG), false);
    assert.equal(injetados.length, 0);
});

console.log(`\n${total} verificações passaram.`);
