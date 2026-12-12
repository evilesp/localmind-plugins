'use strict';
// Wersja CLI: /ha list [domena] · state <encja> · call <domena.usługa> [encja] [json]
module.exports.register = (api) => {
  const { t, ui } = api;
  api.command('ha', {
    pl: 'Home Assistant: list · state · call', en: 'Home Assistant: list · state · call',
    args: () => ['list', 'list light', 'list switch', 'list sensor', 'state ', 'call light.turn_on ', 'call light.turn_off ', 'settings'].map((v) => ({ value: v, info: '' })),
    run: async (app, arg) => {
      const [action = 'list', a, b, ...rest] = arg.split(/\s+/).filter(Boolean);
      if (action === 'settings') return app.command('/plugin settings home-assistant');
      if (!api.settings.get('token')) return app.command('/plugin settings home-assistant');
      if (action === 'state') return ui.print(a ? await api.engine.call('ha_state', { entity_id: a }) : '/ha state light.salon');
      if (action === 'call') {
        const [domain, service] = String(a || '').split('.');
        if (!service) return ui.note('/ha call light.turn_on light.salon {"brightness":128}');
        return ui.ok(await api.engine.call('ha_call', { domain, service, entity_id: b, data: rest.join(' ') || undefined }));
      }
      ui.print(await api.engine.call('ha_list', { domain: a || '' }));
    },
  });
};
