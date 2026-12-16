/* Provider selection and secret separation, with synthetic local API responses. */
const {chromium}=require('playwright-core');
const fs=require('fs'),http=require('http'),path=require('path'),assert=require('assert');
const root=path.join(__dirname,'../app/panel'),fixtures=JSON.parse(fs.readFileSync(process.argv[2]));
(async()=>{
 const server=http.createServer((req,res)=>{const file=path.join(root,req.url==='/'?'index.html':req.url.slice(1));if(!fs.existsSync(file)){res.writeHead(404).end();return;}res.setHeader('content-type',file.endsWith('.js')?'application/javascript':file.endsWith('.css')?'text/css':file.endsWith('.png')?'image/png':'text/html');res.end(fs.readFileSync(file));});
 await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));const browser=await chromium.launch({executablePath:process.env.MINI_TEST_CHROMIUM||undefined,headless:true});let scenarios=0;
 try{for(const language of ['pl','en'])for(const width of [1440,390]){
  const state=structuredClone(fixtures.devices);state.onboarding={...state.onboarding,completed:true,required:false,step:'finish'};
  state.ai_backend={...state.ai_backend,backend:'codex',revision:'synthetic-before',providers:{openai:{backend:'openai',model:'gpt-6.2-sol',web_search:true,api_key_configured:true,api_key_saved:true},deepseek:{backend:'deepseek',model:'deepseek-flash',web_search:false,api_key_configured:false,api_key_saved:false}}};
  const context=await browser.newContext({viewport:{width,height:1000}});const page=await context.newPage(),errors=[],requests=[];
  page.on('pageerror',e=>errors.push(e.message));await page.addInitScript(language=>localStorage.setItem('spoofoogle.ui-language',language),language);
  await page.route('**/api/**',async route=>{const endpoint=new URL(route.request().url()).pathname;let result={};
   if(endpoint==='/api/session')result={configured:true,authenticated:true};
   else if(endpoint==='/api/state')result=state;
   else if(endpoint==='/api/ai/models'){const data=route.request().postDataJSON();requests.push({endpoint,data});result={models:data.provider==='deepseek'?['deepseek-flash','deepseek-v4-pro']:['gpt-6.2-sol']};}
   else if(endpoint==='/api/ai/key/delete'){const data=route.request().postDataJSON();requests.push({endpoint,data});const profile={...state.ai_backend.providers[data.provider],api_key_configured:false,api_key_saved:false,connection_check:{ok:false}};state.ai_backend={...state.ai_backend,...(state.ai_backend.backend===data.provider?profile:{}),revision:'synthetic-deleted',providers:{...state.ai_backend.providers,[data.provider]:profile}};result={ai_backend:state.ai_backend};}
   else if(endpoint==='/api/ai/usage'){const data=route.request().postDataJSON();requests.push({endpoint,data});result=data.provider==='deepseek'?{provider:'deepseek',status:'ok',available:true,balances:[{currency:'USD',total_balance:'12.50'}],checked_at:Date.now()/1000}:{provider:'codex',status:'ok',windows:[{bucket:'codex',used_percent:25,window_minutes:300,resets_at:Date.now()/1000+3600},{bucket:'codex',used_percent:10,window_minutes:10080,resets_at:Date.now()/1000+86400}],daily_available:false,checked_at:Date.now()/1000};}
   else if(endpoint==='/api/codex/models')result={models:[{id:'synthetic-codex-model',name:'Synthetic Codex'}]};
   else if(endpoint==='/api/stt'){const data=route.request().postDataJSON();requests.push({endpoint,data});state.ai_backend={...state.ai_backend,stt:{provider:data.provider,api_key_saved:true},revision:'synthetic-stt-saved'};result={ai_backend:state.ai_backend};}
   else if(endpoint==='/api/ai'&&route.request().postDataJSON().backend==='claude'){const data=route.request().postDataJSON();requests.push({endpoint,data});state.ai_backend={...state.ai_backend,backend:'claude',claude:{...state.ai_backend.claude,model:data.claude_model},connection_check:{ok:true},revision:'synthetic-claude-saved'};result={ai_backend:state.ai_backend};}
   else if(endpoint==='/api/ai'&&route.request().postDataJSON().backend==='codex'){const data=route.request().postDataJSON();requests.push({endpoint,data});state.ai_backend={...state.ai_backend,backend:'codex',cli_model:data.cli_model,revision:'synthetic-cli-saved'};result={ai_backend:state.ai_backend};}
   else if(endpoint==='/api/ai'){const data=route.request().postDataJSON();requests.push({endpoint,data});const profile={backend:'deepseek',model:data.model,web_search:false,api_key_configured:true,api_key_saved:true,connection_check:{ok:true}};state.ai_backend={...state.ai_backend,...profile,revision:'synthetic-saved',providers:{...state.ai_backend.providers,deepseek:profile}};result={ai_backend:state.ai_backend};}
   else if(endpoint==='/api/settings'){const data=route.request().postDataJSON();requests.push({endpoint,data});Object.assign(state.settings.agent,data.agent);state.settings.revision='assistant-preferences-saved';result={settings:state.settings};}
   else if(endpoint==='/api/areas')result={areas:[],devices:[]};
   else result={codex_auth:state.codex_auth,models:[]};
   await route.fulfill({contentType:'application/json',body:JSON.stringify(result)});
  });
  await page.goto('http://127.0.0.1:'+server.address().port+'/#ai');await page.locator('#ai-provider').waitFor();
  const pipeline=await page.evaluate(()=>{const original=state;try{return ['codex','openai','deepseek'].map(backend=>{state={...original,settings:{...original.settings,model:'synthetic-codex-model',backend:'codex'},ai_backend:{...original.ai_backend,backend}};return [pipelineRows(null)[2][1],pipelineRows({model:'Google Nest Mini',room:'Demo'})[2][1]];});}finally{state=original;}});
  assert.deepEqual(pipeline,[['Codex CLI · synthetic-codex-model','Codex CLI · synthetic-codex-model'],['OpenAI API · gpt-6.2-sol','OpenAI API · gpt-6.2-sol'],['DeepSeek API · deepseek-flash','DeepSeek API · deepseek-flash']]);

  await page.locator('#ai-provider').selectOption('openai');await page.locator('#openai-api-key').fill('sk-synthetic-openai-draft-123456');
  await page.locator('#ai-provider').selectOption('deepseek');assert.equal(await page.locator('#openai-api-key').inputValue(),'','switch must clear another provider’s draft key');
  assert(await page.locator('[data-delete-api-key]').isDisabled());assert.equal(await page.locator('[name=clear_api_key]').count(),0);
  assert.equal(await page.locator('#api-model').inputValue(),'deepseek-flash');assert(!await page.locator('#api-web-search-field').isVisible());assert(!await page.locator('#codex-auth-controls').isVisible());
  const key='sk-synthetic-deepseek-draft-123456';await page.locator('#openai-api-key').fill(key);await page.locator('[data-api-models]').click();await page.waitForFunction(()=>document.querySelector('#api-model-status').textContent.includes('2'));
  const modelRequest=requests.filter(r=>r.endpoint.endsWith('/models')).at(-1).data;assert.equal(modelRequest.provider,'deepseek');assert.equal(modelRequest.api_key,key);
  await page.locator('#api-model').selectOption('deepseek-v4-pro');const nextLanguage=language==='pl'?'en':'pl';await page.locator('.header-actions [data-ui-language]').selectOption(nextLanguage);
  assert.equal(await page.locator('#ai-provider').inputValue(),'deepseek');assert.equal(await page.locator('#api-model').inputValue(),'deepseek-v4-pro');assert.equal(await page.locator('#openai-api-key').inputValue(),key);
  await page.evaluate(()=>refresh({background:true}));assert.equal(await page.locator('#openai-api-key').inputValue(),key,'polling keeps drafts');
  await page.locator('#ai-backend-form button[type=submit]').click();await page.waitForFunction(()=>state.ai_backend.revision==='synthetic-saved');
  const save=requests.find(r=>r.endpoint==='/api/ai').data;assert.equal(save.backend,'deepseek');assert.equal(save.api_provider,'deepseek');assert.equal(save.api_key,key);assert.equal(save.model,'deepseek-v4-pro');assert.equal(save.web_search,false);
  await page.waitForFunction(()=>document.querySelector('#openai-api-key').value==='');assert(await page.locator('#ai-backend-status .is-connected').count());assert(!await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth+2));assert.deepEqual(errors,[]);
  assert.equal(await page.locator('#ai-provider option[value=deepseek]').textContent(),'DeepSeek API');assert.equal(await page.locator('#ai-provider option[value=openai]').textContent(),'OpenAI API');
  await page.locator('[data-account-usage]').click();await page.waitForFunction(()=>document.querySelector('#ai-account-usage').textContent.includes('12.50 USD'));
  await page.evaluate(()=>refresh({background:true}));assert((await page.locator('#ai-account-usage').textContent()).includes('12.50 USD'));
  await page.locator('#ai-provider').selectOption('codex');await page.locator('[data-account-usage]').click();await page.waitForFunction(()=>document.querySelector('#ai-account-usage').textContent.includes('25%'));assert((await page.locator('#ai-account-usage').textContent()).includes('5 h'));assert((await page.locator('#ai-account-usage').textContent()).includes(nextLanguage==='pl'?'tygodniowy':'Weekly'));
  await page.locator('#ai-provider').selectOption('openai');assert.equal(await page.locator('#ai-account-usage a[href*=billing]').count(),1);assert.equal(await page.locator('[data-account-usage]').count(),0);
  assert.deepEqual(errors,[]);assert(!await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth+2));
  await page.locator('#ai-provider').selectOption('deepseek');assert(await page.locator('[data-delete-api-key]').isEnabled());
  await page.locator('[data-delete-api-key]').click();await page.waitForFunction(()=>state.ai_backend.revision==='synthetic-deleted');
  assert.equal(await page.locator('#ai-provider').inputValue(),'deepseek');assert(await page.locator('[data-delete-api-key]').isDisabled());
  const deletion=requests.find(r=>r.endpoint==='/api/ai/key/delete').data;assert.equal(deletion.provider,'deepseek');assert.equal(deletion.expected_revision,'synthetic-saved');
  assert.equal(await page.evaluate(()=>state.ai_backend.backend),'deepseek');assert(await page.evaluate(()=>state.ai_backend.providers.openai.api_key_saved));
  await page.locator('#ai-provider').selectOption('codex');assert(await page.locator('#cli-model').isVisible());assert.equal(await page.locator('#ai-backend-form #cli-model').count(),1);assert.equal(await page.locator('#agent-form #cli-model').count(),0);
  await page.locator('[data-cli-models]').click();await page.waitForFunction(()=>[...document.querySelector('#cli-model').options].some(o=>o.value==='synthetic-codex-model'));
  await page.locator('#cli-model').selectOption('synthetic-codex-model');await page.locator('#ai-backend-form button[type=submit]').click();await page.waitForFunction(()=>state.ai_backend.revision==='synthetic-cli-saved');
  const cliSave=requests.filter(r=>r.endpoint==='/api/ai').at(-1).data;assert.equal(cliSave.backend,'codex');assert.equal(cliSave.cli_model,'synthetic-codex-model');assert.equal(await page.locator('#cli-model').inputValue(),'synthetic-codex-model');
  await page.locator('[data-settings-section=responses]').click();assert.equal(await page.locator('#agent-form [name=cli_model]').count(),0);assert(await page.locator('#effort').isVisible());
  await page.locator('#agent-form details summary').click();
  assert.equal(await page.locator('#assistant-name').count(),1);
  assert.equal(await page.locator('#agent-form #assistant-name').count(),0,'identity belongs in Context');
  assert.equal(await page.locator('#assistant-temperature').inputValue(),'celsius');
  assert.equal(await page.locator('#assistant-time-format').inputValue(),'24h');
  assert.equal(await page.locator('#assistant-timezone').inputValue(),'server');
  await page.locator('#assistant-temperature').selectOption('fahrenheit');await page.locator('#assistant-time-format').selectOption('12h');await page.locator('#assistant-timezone').fill('Europe/Warsaw');
  await page.locator('#agent-form button:not([type])').click();await page.waitForFunction(()=>!savingSettings&&!dirty);
  const preferenceSave=requests.findLast(x=>x.endpoint==='/api/settings').data;
  assert.equal(preferenceSave.agent.temperature_unit,'fahrenheit');assert.equal(preferenceSave.agent.timezone,'Europe/Warsaw');assert.equal(preferenceSave.agent.time_format,'12h');
  assert(!Object.hasOwn(preferenceSave.agent,'assistant_name'),'answer saves do not overwrite identity');
  await page.locator('[data-settings-section=context]').click();
  assert(await page.locator('#assistant-name').isVisible());assert(await page.locator('#house-default-instructions').isVisible());
  assert.equal(await page.locator('#house-default-instructions').getAttribute('readonly'),'');
  assert.equal(await page.locator('#house-context-form #house-default-instructions').count(),0,'base instructions use a separate form from household facts');
  const oldHouse=await page.locator('#house-context').inputValue();
  await page.locator('#assistant-name').fill('Astra');await page.locator('#assistant-gender').selectOption('feminine');
  await page.evaluate(()=>refresh({background:true}));assert.equal(await page.locator('#assistant-name').inputValue(),'Astra');
  await page.locator('#assistant-identity-form button:not([type])').click();await page.waitForFunction(()=>!savingSettings&&!dirty);
  const identitySave=requests.findLast(x=>x.endpoint==='/api/settings').data;
  assert.deepEqual(identitySave.agent,{assistant_name:'Astra',grammatical_gender:'feminine'});
  assert.equal(await page.locator('#house-context').inputValue(),oldHouse,'showing instructions does not fill the user context');
  await page.reload();await page.locator('[data-settings-section=context]').click();
  assert.equal(await page.locator('#assistant-name').inputValue(),'Astra');
  await page.locator('[data-settings-section=responses]').click();await page.locator('#agent-form details summary').click();
  assert.equal(await page.locator('#assistant-temperature').inputValue(),'fahrenheit');
  await page.locator('.header-actions [data-ui-language]').selectOption(nextLanguage);
assert.deepEqual(errors,[]);
  const billing=await page.evaluate(()=>{const backend=state.ai_backend,picker=document.querySelector('#ai-provider'),before=picker.value;try{state.ai_backend={...backend,backend:'openai',providers:{...backend.providers,openai:{last_error:{error_code:'insufficient_balance'}}}};picker.value='openai';return {status:aiBackendStatus(),balance:recentTable([{timestamp:1,stream:1,route:'ai',ai_backend:'openai',ai_error:true,ai_error_code:'insufficient_balance'}]),rate:recentTable([{timestamp:1,stream:1,route:'ai',ai_backend:'deepseek',ai_error:true,ai_error_code:'rate_limited'}]),old:recentTable([{timestamp:1,stream:1,route:'ai',ai_backend:'openai',ai_error:true}]),action:recentTable([{timestamp:1,stream:1,route:'ai',ai_backend:'openai',ai_error:true,ai_error_code:'insufficient_balance',ai_action_unconfirmed:true}])};}finally{state.ai_backend=backend;picker.value=before;}});
  assert(billing.status.includes(nextLanguage==='pl'?'Brak środków API':'No API credit'));assert(!billing.status.includes('is-connected'));assert(billing.balance.includes('amber'));assert(billing.rate.includes(nextLanguage==='pl'?'Limit zapytań':'Request limit'));assert(billing.old.includes(nextLanguage==='pl'?'Błąd API':'API error'));assert(billing.action.includes(nextLanguage==='pl'?'Brak potwierdzenia HA':'HA unconfirmed'));
  await page.locator('nav [data-page=timers]').click();await page.evaluate(()=>{selectedSpeaker=state.speakers[0].speaker_id;state.timers_enabled=true;state.timer_panel_create=false;state.settings.voice_commands={base_language:'en',phrases:{timer_create:['set a timer for {duration}'],timer_stop:['stop']},units:{seconds:['second','seconds']}};render();});
  assert.equal(await page.locator('[data-timer-action=test]').count(),0);assert.equal(await page.locator('#timer-form').count(),0);assert((await page.locator('.native-timer-guide').textContent()).includes('set a timer for 5 seconds'));
  await page.evaluate(()=>{state.settings.voice_commands={base_language:'pl',phrases:{timer_create:['ustaw timer na {duration}'],timer_stop:['stop']},units:{seconds:['sekundę','sekundy','sekund']}};render();});assert((await page.locator('.native-timer-guide').textContent()).includes('ustaw timer na 5 sekund'));
  await page.evaluate(()=>{state.settings.voice_commands={base_language:'en',phrases:{timer_create:['my timer {duration}'],timer_stop:['quiet now']},units:{seconds:['ticks']}};render();});assert((await page.locator('.native-timer-guide').textContent()).includes('my timer 5 ticks'));assert((await page.locator('.native-timer-guide').textContent()).includes('quiet now'));
  await page.evaluate(()=>{selectedSpeaker='all';render();});assert.equal(await page.locator('[data-timer-action]').count(),0);
  await page.evaluate(()=>{selectedSpeaker=state.speakers[0].speaker_id;state.timer_panel_create=true;state.timers=[];render();});assert(await page.locator('[data-timer-action=test]').isEnabled());
  await page.evaluate(()=>{state.timers=[{state:'pending',created:1,due:2,name:'Synthetic',device_name:'Synthetic',backend:'local'}];render();});assert(await page.locator('[data-timer-action=test]').isDisabled());assert.deepEqual(errors,[]);
  await page.evaluate(()=>{dirtyForms.clear();dirty=false;});await page.locator('nav [data-page=ai]').click();await page.locator('[data-settings-section=connections]').click();await page.locator('#ai-provider').selectOption('claude');
  assert(await page.locator('#claude-controls').isVisible());assert(!await page.locator('#codex-auth-controls').isVisible());assert(!await page.locator('#openai-fields').isVisible());assert.equal(await page.locator('[data-account-usage]').count(),0);
  await page.locator('#claude-model').selectOption('sonnet');await page.locator('#ai-backend-form button[type=submit]').click();await page.waitForFunction(()=>state.ai_backend.revision==='synthetic-claude-saved'&&!savingSettings);
  const claudeSave=requests.filter(r=>r.endpoint==='/api/ai').at(-1).data;assert.deepEqual(Object.keys(claudeSave).sort(),['backend','claude_model','expected_revision']);assert.equal(claudeSave.claude_model,'sonnet');
  assert(await page.locator('#ai-backend-status .is-connected').count());assert.equal(await page.locator('#claude-model').inputValue(),'sonnet');
  if(process.env.UI_SHOTS&&width===1440)await page.screenshot({path:process.env.UI_SHOTS+'/claude-'+language+'.png',fullPage:true});
  await page.locator('nav [data-page=speech]').click();await page.locator('[data-settings-section=voice]').click();await page.locator('#stt-provider').selectOption('groq');await page.locator('#groq-api-key').fill('gsk_synthetic_key_1234567890');
  await page.evaluate(()=>refresh({background:true}));assert.equal(await page.locator('#groq-api-key').inputValue(),'gsk_synthetic_key_1234567890');
  await page.locator('#cloud-stt-form button[type=submit]').click();await page.waitForFunction(()=>state.ai_backend.revision==='synthetic-stt-saved'&&!savingSettings);
  const sttSave=requests.find(r=>r.endpoint==='/api/stt').data;assert.equal(sttSave.provider,'groq');assert.equal(sttSave.api_key,'gsk_synthetic_key_1234567890');assert.equal(await page.locator('#groq-api-key').inputValue(),'');assert.equal(await page.locator('#stt-provider').inputValue(),'groq');
  assert.equal(await page.evaluate(()=>pipelineRows(null)[1][1]),'Groq · Whisper Large v3 Turbo');assert(!await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth+2));assert.deepEqual(errors,[]);
  if(process.env.UI_SHOTS&&width===1440)await page.screenshot({path:process.env.UI_SHOTS+'/groq-'+language+'.png',fullPage:true});
  scenarios++;await context.close();
 }}finally{await browser.close();await new Promise(resolve=>server.close(resolve));}
 console.log(JSON.stringify({scenarios,errors:0}));
})().catch(error=>{console.error(error);process.exit(1);});
