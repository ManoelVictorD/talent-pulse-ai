/* ==========================================================================
   Analytics amigável à LGPD (Plausible/Umami) — P3 (2026-12-06, arsenal)
   Carregador com flag de configuração, DESATIVADO por padrão.
   HOJE o projeto não envia nada a lugar nenhum: não existe instância
   auto-hospedada de Plausible/Umami, e a regra de custo zero proíbe
   assinar o cloud pago. O snippet só injeta o script de analytics
   quando CONFIG.enabled for true E os demais campos estiverem
   preenchidos com valores válidos — fora isso, este arquivo é inerte.
   Como ativar: ver docs/analytics.md.
   ATENÇÃO: o dashboard é Streamlit e NÃO carrega este arquivo — o
   Streamlit não permite injetar scripts arbitrários na página. O
   carregador existe pronto para uma futura página estática do projeto
   (ex.: uma landing page) e segue o mesmo padrão do meu-portfolio e
   do site-lafaiat; só muda a configuração por site.
   ========================================================================== */
(function () {
    'use strict';

    /* CONFIG — a única coisa a editar para ativar (ver docs/analytics.md).
       enabled: false = desligado (padrão; nada é carregado, nada é enviado).
       provider: 'plausible' | 'umami'.
       scriptUrl: URL HTTPS completa do script da SUA instância auto-hospedada
         (ex.: 'https://analytics.exemplo.com/js/script.js'). Nunca apontar
         para um endpoint que não existe.
       siteId: Plausible = domínio público do dashboard quando ele for
         publicado (hoje ele roda só local, em localhost:8501);
         Umami = o website-id (UUID) criado no painel da instância. */
    var CONFIG = {
        enabled: false,
        provider: 'plausible',
        scriptUrl: '',
        siteId: ''
    };

    /* A config só vale se estiver completa E segura: ativada, provedor
       conhecido, script em HTTPS (nunca http, nunca javascript:) e siteId
       sem espaços/aspas. Qualquer outra coisa = não carregar. */
    function isValidConfig(cfg) {
        if (!cfg || cfg.enabled !== true) {
            return false;
        }
        if (cfg.provider !== 'plausible' && cfg.provider !== 'umami') {
            return false;
        }
        if (typeof cfg.scriptUrl !== 'string' || cfg.scriptUrl.indexOf('https://') !== 0) {
            return false;
        }
        try {
            new URL(cfg.scriptUrl);
        } catch (e) {
            return false;
        }
        if (typeof cfg.siteId !== 'string' || cfg.siteId.trim() === '') {
            return false;
        }
        if (/[\s"']/.test(cfg.siteId)) {
            return false;
        }
        return true;
    }

    /* Atributos do <script> a injetar (null = não injetar nada).
       Plausible identifica o site por data-domain; Umami, por
       data-website-id. */
    function scriptAttributes(cfg) {
        if (!isValidConfig(cfg)) {
            return null;
        }
        var attrs = { src: cfg.scriptUrl };
        if (cfg.provider === 'plausible') {
            attrs['data-domain'] = cfg.siteId;
        } else {
            attrs['data-website-id'] = cfg.siteId;
        }
        return attrs;
    }

    /* Injeta o script no <head>. Scripts criados via DOM já são assíncronos
       por natureza — não há defer a configurar aqui; Plausible e Umami
       suportam carregamento assíncrono. Devolve true se injetou. */
    function init(doc, cfg) {
        var attrs = scriptAttributes(cfg);
        if (!attrs || !doc || typeof doc.createElement !== 'function') {
            return false;
        }
        var head = doc.head || (doc.getElementsByTagName
            ? doc.getElementsByTagName('head')[0] : null);
        if (!head || typeof head.appendChild !== 'function') {
            return false;
        }
        var script = doc.createElement('script');
        script.setAttribute('src', attrs.src);
        if (attrs['data-domain']) {
            script.setAttribute('data-domain', attrs['data-domain']);
        }
        if (attrs['data-website-id']) {
            script.setAttribute('data-website-id', attrs['data-website-id']);
        }
        head.appendChild(script);
        return true;
    }

    if (typeof document !== 'undefined') {
        init(document, CONFIG);
    }

    /* Exporta as funções puras para testes em Node (node js/analytics.test.js).
       No navegador, `module` não existe e nada disso roda. */
    if (typeof module !== 'undefined' && module.exports) {
        module.exports = {
            CONFIG: CONFIG,
            isValidConfig: isValidConfig,
            scriptAttributes: scriptAttributes,
            init: init
        };
    }
})();
