var e,t,i,s,o,r;const n=globalThis,a=n.ShadowRoot&&(void 0===n.ShadyCSS||n.ShadyCSS.nativeShadow)&&"adoptedStyleSheets"in Document.prototype&&"replace"in CSSStyleSheet.prototype,l=Symbol(),d=new WeakMap;let c=class{constructor(e,t,i){if(this._$cssResult$=!0,i!==l)throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");this.cssText=e,this.t=t}get styleSheet(){let e=this.o;const t=this.t;if(a&&void 0===e){const i=void 0!==t&&1===t.length;i&&(e=d.get(t)),void 0===e&&((this.o=e=new CSSStyleSheet).replaceSync(this.cssText),i&&d.set(t,e))}return e}toString(){return this.cssText}};const u=e=>new c("string"==typeof e?e:e+"",void 0,l),p=(e,...t)=>{const i=1===e.length?e[0]:t.reduce((t,i,s)=>t+(e=>{if(!0===e._$cssResult$)return e.cssText;if("number"==typeof e)return e;throw Error("Value passed to 'css' function must be a 'css' function result: "+e+". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.")})(i)+e[s+1],e[0]);return new c(i,e,l)},h=a?e=>e:e=>e instanceof CSSStyleSheet?(e=>{let t="";for(const i of e.cssRules)t+=i.cssText;return u(t)})(e):e,{is:g,defineProperty:f,getOwnPropertyDescriptor:_,getOwnPropertyNames:m,getOwnPropertySymbols:v,getPrototypeOf:y}=Object,b=globalThis,x=b.trustedTypes,w=x?x.emptyScript:"",$=b.reactiveElementPolyfillSupport,k=(e,t)=>e,A={toAttribute(e,t){switch(t){case Boolean:e=e?w:null;break;case Object:case Array:e=null==e?e:JSON.stringify(e)}return e},fromAttribute(e,t){let i=e;switch(t){case Boolean:i=null!==e;break;case Number:i=null===e?null:Number(e);break;case Object:case Array:try{i=JSON.parse(e)}catch(e){i=null}}return i}},S=(e,t)=>!g(e,t),C={attribute:!0,type:String,converter:A,reflect:!1,useDefault:!1,hasChanged:S};null!==(e=Symbol.metadata)&&void 0!==e||(Symbol.metadata=Symbol("metadata")),null!==(t=b.litPropertyMetadata)&&void 0!==t||(b.litPropertyMetadata=new WeakMap);let E=class extends HTMLElement{static addInitializer(e){var t;this._$Ei(),(null!==(t=this.l)&&void 0!==t?t:this.l=[]).push(e)}static get observedAttributes(){return this.finalize(),this._$Eh&&[...this._$Eh.keys()]}static createProperty(e,t=C){if(t.state&&(t.attribute=!1),this._$Ei(),this.prototype.hasOwnProperty(e)&&((t=Object.create(t)).wrapped=!0),this.elementProperties.set(e,t),!t.noAccessor){const i=Symbol(),s=this.getPropertyDescriptor(e,i,t);void 0!==s&&f(this.prototype,e,s)}}static getPropertyDescriptor(e,t,i){var s;const{get:o,set:r}=null!==(s=_(this.prototype,e))&&void 0!==s?s:{get(){return this[t]},set(e){this[t]=e}};return{get:o,set(t){const s=null==o?void 0:o.call(this);null==r||r.call(this,t),this.requestUpdate(e,s,i)},configurable:!0,enumerable:!0}}static getPropertyOptions(e){var t;return null!==(t=this.elementProperties.get(e))&&void 0!==t?t:C}static _$Ei(){if(this.hasOwnProperty(k("elementProperties")))return;const e=y(this);e.finalize(),void 0!==e.l&&(this.l=[...e.l]),this.elementProperties=new Map(e.elementProperties)}static finalize(){if(this.hasOwnProperty(k("finalized")))return;if(this.finalized=!0,this._$Ei(),this.hasOwnProperty(k("properties"))){const e=this.properties,t=[...m(e),...v(e)];for(const i of t)this.createProperty(i,e[i])}const e=this[Symbol.metadata];if(null!==e){const t=litPropertyMetadata.get(e);if(void 0!==t)for(const[e,i]of t)this.elementProperties.set(e,i)}this._$Eh=new Map;for(const[e,t]of this.elementProperties){const i=this._$Eu(e,t);void 0!==i&&this._$Eh.set(i,e)}this.elementStyles=this.finalizeStyles(this.styles)}static finalizeStyles(e){const t=[];if(Array.isArray(e)){const i=new Set(e.flat(1/0).reverse());for(const e of i)t.unshift(h(e))}else void 0!==e&&t.push(h(e));return t}static _$Eu(e,t){const i=t.attribute;return!1===i?void 0:"string"==typeof i?i:"string"==typeof e?e.toLowerCase():void 0}constructor(){super(),this._$Ep=void 0,this.isUpdatePending=!1,this.hasUpdated=!1,this._$Em=null,this._$Ev()}_$Ev(){var e;this._$ES=new Promise(e=>this.enableUpdating=e),this._$AL=new Map,this._$E_(),this.requestUpdate(),null===(e=this.constructor.l)||void 0===e||e.forEach(e=>e(this))}addController(e){var t,i;(null!==(t=this._$EO)&&void 0!==t?t:this._$EO=new Set).add(e),void 0!==this.renderRoot&&this.isConnected&&(null===(i=e.hostConnected)||void 0===i||i.call(e))}removeController(e){var t;null===(t=this._$EO)||void 0===t||t.delete(e)}_$E_(){const e=new Map,t=this.constructor.elementProperties;for(const i of t.keys())this.hasOwnProperty(i)&&(e.set(i,this[i]),delete this[i]);e.size>0&&(this._$Ep=e)}createRenderRoot(){var e;const t=null!==(e=this.shadowRoot)&&void 0!==e?e:this.attachShadow(this.constructor.shadowRootOptions);return((e,t)=>{if(a)e.adoptedStyleSheets=t.map(e=>e instanceof CSSStyleSheet?e:e.styleSheet);else for(const i of t){const t=document.createElement("style"),s=n.litNonce;void 0!==s&&t.setAttribute("nonce",s),t.textContent=i.cssText,e.appendChild(t)}})(t,this.constructor.elementStyles),t}connectedCallback(){var e,t;null!==(e=this.renderRoot)&&void 0!==e||(this.renderRoot=this.createRenderRoot()),this.enableUpdating(!0),null===(t=this._$EO)||void 0===t||t.forEach(e=>{var t;return null===(t=e.hostConnected)||void 0===t?void 0:t.call(e)})}enableUpdating(e){}disconnectedCallback(){var e;null===(e=this._$EO)||void 0===e||e.forEach(e=>{var t;return null===(t=e.hostDisconnected)||void 0===t?void 0:t.call(e)})}attributeChangedCallback(e,t,i){this._$AK(e,i)}_$ET(e,t){var i;const s=this.constructor.elementProperties.get(e),o=this.constructor._$Eu(e,s);if(void 0!==o&&!0===s.reflect){const r=(void 0!==(null===(i=s.converter)||void 0===i?void 0:i.toAttribute)?s.converter:A).toAttribute(t,s.type);this._$Em=e,null==r?this.removeAttribute(o):this.setAttribute(o,r),this._$Em=null}}_$AK(e,t){var i,s,o;const r=this.constructor,n=r._$Eh.get(e);if(void 0!==n&&this._$Em!==n){const e=r.getPropertyOptions(n),a="function"==typeof e.converter?{fromAttribute:e.converter}:void 0!==(null===(i=e.converter)||void 0===i?void 0:i.fromAttribute)?e.converter:A;this._$Em=n;const l=a.fromAttribute(t,e.type);this[n]=null!==(o=null!=l?l:null===(s=this._$Ej)||void 0===s?void 0:s.get(n))&&void 0!==o?o:l,this._$Em=null}}requestUpdate(e,t,i,s=!1,o){var r,n;if(void 0!==e){const a=this.constructor;if(!1===s&&(o=this[e]),null!=i||(i=a.getPropertyOptions(e)),!((null!==(r=i.hasChanged)&&void 0!==r?r:S)(o,t)||i.useDefault&&i.reflect&&o===(null===(n=this._$Ej)||void 0===n?void 0:n.get(e))&&!this.hasAttribute(a._$Eu(e,i))))return;this.C(e,t,i)}!1===this.isUpdatePending&&(this._$ES=this._$EP())}C(e,t,{useDefault:i,reflect:s,wrapped:o},r){var n,a,l;i&&!(null!==(n=this._$Ej)&&void 0!==n?n:this._$Ej=new Map).has(e)&&(this._$Ej.set(e,null!==(a=null!=r?r:t)&&void 0!==a?a:this[e]),!0!==o||void 0!==r)||(this._$AL.has(e)||(this.hasUpdated||i||(t=void 0),this._$AL.set(e,t)),!0===s&&this._$Em!==e&&(null!==(l=this._$Eq)&&void 0!==l?l:this._$Eq=new Set).add(e))}async _$EP(){this.isUpdatePending=!0;try{await this._$ES}catch(e){Promise.reject(e)}const e=this.scheduleUpdate();return null!=e&&await e,!this.isUpdatePending}scheduleUpdate(){return this.performUpdate()}performUpdate(){var e,t;if(!this.isUpdatePending)return;if(!this.hasUpdated){if(null!==(e=this.renderRoot)&&void 0!==e||(this.renderRoot=this.createRenderRoot()),this._$Ep){for(const[e,t]of this._$Ep)this[e]=t;this._$Ep=void 0}const t=this.constructor.elementProperties;if(t.size>0)for(const[e,i]of t){const{wrapped:t}=i,s=this[e];!0!==t||this._$AL.has(e)||void 0===s||this.C(e,void 0,i,s)}}let i=!1;const s=this._$AL;try{i=this.shouldUpdate(s),i?(this.willUpdate(s),null===(t=this._$EO)||void 0===t||t.forEach(e=>{var t;return null===(t=e.hostUpdate)||void 0===t?void 0:t.call(e)}),this.update(s)):this._$EM()}catch(s){throw i=!1,this._$EM(),s}i&&this._$AE(s)}willUpdate(e){}_$AE(e){var t;null===(t=this._$EO)||void 0===t||t.forEach(e=>{var t;return null===(t=e.hostUpdated)||void 0===t?void 0:t.call(e)}),this.hasUpdated||(this.hasUpdated=!0,this.firstUpdated(e)),this.updated(e)}_$EM(){this._$AL=new Map,this.isUpdatePending=!1}get updateComplete(){return this.getUpdateComplete()}getUpdateComplete(){return this._$ES}shouldUpdate(e){return!0}update(e){this._$Eq&&(this._$Eq=this._$Eq.forEach(e=>this._$ET(e,this[e]))),this._$EM()}updated(e){}firstUpdated(e){}};E.elementStyles=[],E.shadowRootOptions={mode:"open"},E[k("elementProperties")]=new Map,E[k("finalized")]=new Map,null==$||$({ReactiveElement:E}),(null!==(i=b.reactiveElementVersions)&&void 0!==i?i:b.reactiveElementVersions=[]).push("2.1.2");const M=globalThis,j=e=>e,z=M.trustedTypes,O=z?z.createPolicy("lit-html",{createHTML:e=>e}):void 0,P="$lit$",N=`lit$${Math.random().toFixed(9).slice(2)}$`,U="?"+N,T=`<${U}>`,F=document,R=()=>F.createComment(""),B=e=>null===e||"object"!=typeof e&&"function"!=typeof e,H=Array.isArray,L="[ \t\n\f\r]",q=/<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g,W=/-->/g,D=/>/g,I=RegExp(`>|${L}(?:([^\\s"'>=/]+)(${L}*=${L}*(?:[^ \t\n\f\r"'\`<>=]|("|')|))|$)`,"g"),V=/'/g,G=/"/g,X=/^(?:script|style|textarea|title)$/i,Z=e=>(t,...i)=>({_$litType$:e,strings:t,values:i}),Y=Z(1),K=Z(2),J=Symbol.for("lit-noChange"),Q=Symbol.for("lit-nothing"),ee=new WeakMap,te=F.createTreeWalker(F,129);function ie(e,t){if(!H(e)||!e.hasOwnProperty("raw"))throw Error("invalid template strings array");return void 0!==O?O.createHTML(t):t}const se=(e,t)=>{const i=e.length-1,s=[];let o,r=2===t?"<svg>":3===t?"<math>":"",n=q;for(let t=0;t<i;t++){const i=e[t];let a,l,d=-1,c=0;for(;c<i.length&&(n.lastIndex=c,l=n.exec(i),null!==l);)c=n.lastIndex,n===q?"!--"===l[1]?n=W:void 0!==l[1]?n=D:void 0!==l[2]?(X.test(l[2])&&(o=RegExp("</"+l[2],"g")),n=I):void 0!==l[3]&&(n=I):n===I?">"===l[0]?(n=null!=o?o:q,d=-1):void 0===l[1]?d=-2:(d=n.lastIndex-l[2].length,a=l[1],n=void 0===l[3]?I:'"'===l[3]?G:V):n===G||n===V?n=I:n===W||n===D?n=q:(n=I,o=void 0);const u=n===I&&e[t+1].startsWith("/>")?" ":"";r+=n===q?i+T:d>=0?(s.push(a),i.slice(0,d)+P+i.slice(d)+N+u):i+N+(-2===d?t:u)}return[ie(e,r+(e[i]||"<?>")+(2===t?"</svg>":3===t?"</math>":"")),s]};class oe{constructor({strings:e,_$litType$:t},i){let s;this.parts=[];let o=0,r=0;const n=e.length-1,a=this.parts,[l,d]=se(e,t);if(this.el=oe.createElement(l,i),te.currentNode=this.el.content,2===t||3===t){const e=this.el.content.firstChild;e.replaceWith(...e.childNodes)}for(;null!==(s=te.nextNode())&&a.length<n;){if(1===s.nodeType){if(s.hasAttributes())for(const e of s.getAttributeNames())if(e.endsWith(P)){const t=d[r++],i=s.getAttribute(e).split(N),n=/([.?@])?(.*)/.exec(t);a.push({type:1,index:o,name:n[2],strings:i,ctor:"."===n[1]?de:"?"===n[1]?ce:"@"===n[1]?ue:le}),s.removeAttribute(e)}else e.startsWith(N)&&(a.push({type:6,index:o}),s.removeAttribute(e));if(X.test(s.tagName)){const e=s.textContent.split(N),t=e.length-1;if(t>0){s.textContent=z?z.emptyScript:"";for(let i=0;i<t;i++)s.append(e[i],R()),te.nextNode(),a.push({type:2,index:++o});s.append(e[t],R())}}}else if(8===s.nodeType)if(s.data===U)a.push({type:2,index:o});else{let e=-1;for(;-1!==(e=s.data.indexOf(N,e+1));)a.push({type:7,index:o}),e+=N.length-1}o++}}static createElement(e,t){const i=F.createElement("template");return i.innerHTML=e,i}}function re(e,t,i=e,s){var o,r,n;if(t===J)return t;let a=void 0!==s?null===(o=i._$Co)||void 0===o?void 0:o[s]:i._$Cl;const l=B(t)?void 0:t._$litDirective$;return(null==a?void 0:a.constructor)!==l&&(null===(r=null==a?void 0:a._$AO)||void 0===r||r.call(a,!1),void 0===l?a=void 0:(a=new l(e),a._$AT(e,i,s)),void 0!==s?(null!==(n=i._$Co)&&void 0!==n?n:i._$Co=[])[s]=a:i._$Cl=a),void 0!==a&&(t=re(e,a._$AS(e,t.values),a,s)),t}class ne{constructor(e,t){this._$AV=[],this._$AN=void 0,this._$AD=e,this._$AM=t}get parentNode(){return this._$AM.parentNode}get _$AU(){return this._$AM._$AU}u(e){var t;const{el:{content:i},parts:s}=this._$AD,o=(null!==(t=null==e?void 0:e.creationScope)&&void 0!==t?t:F).importNode(i,!0);te.currentNode=o;let r=te.nextNode(),n=0,a=0,l=s[0];for(;void 0!==l;){if(n===l.index){let t;2===l.type?t=new ae(r,r.nextSibling,this,e):1===l.type?t=new l.ctor(r,l.name,l.strings,this,e):6===l.type&&(t=new pe(r,this,e)),this._$AV.push(t),l=s[++a]}n!==(null==l?void 0:l.index)&&(r=te.nextNode(),n++)}return te.currentNode=F,o}p(e){let t=0;for(const i of this._$AV)void 0!==i&&(void 0!==i.strings?(i._$AI(e,i,t),t+=i.strings.length-2):i._$AI(e[t])),t++}}class ae{get _$AU(){var e,t;return null!==(t=null===(e=this._$AM)||void 0===e?void 0:e._$AU)&&void 0!==t?t:this._$Cv}constructor(e,t,i,s){var o;this.type=2,this._$AH=Q,this._$AN=void 0,this._$AA=e,this._$AB=t,this._$AM=i,this.options=s,this._$Cv=null===(o=null==s?void 0:s.isConnected)||void 0===o||o}get parentNode(){let e=this._$AA.parentNode;const t=this._$AM;return void 0!==t&&11===(null==e?void 0:e.nodeType)&&(e=t.parentNode),e}get startNode(){return this._$AA}get endNode(){return this._$AB}_$AI(e,t=this){e=re(this,e,t),B(e)?e===Q||null==e||""===e?(this._$AH!==Q&&this._$AR(),this._$AH=Q):e!==this._$AH&&e!==J&&this._(e):void 0!==e._$litType$?this.$(e):void 0!==e.nodeType?this.T(e):(e=>H(e)||"function"==typeof(null==e?void 0:e[Symbol.iterator]))(e)?this.k(e):this._(e)}O(e){return this._$AA.parentNode.insertBefore(e,this._$AB)}T(e){this._$AH!==e&&(this._$AR(),this._$AH=this.O(e))}_(e){this._$AH!==Q&&B(this._$AH)?this._$AA.nextSibling.data=e:this.T(F.createTextNode(e)),this._$AH=e}$(e){var t;const{values:i,_$litType$:s}=e,o="number"==typeof s?this._$AC(e):(void 0===s.el&&(s.el=oe.createElement(ie(s.h,s.h[0]),this.options)),s);if((null===(t=this._$AH)||void 0===t?void 0:t._$AD)===o)this._$AH.p(i);else{const e=new ne(o,this),t=e.u(this.options);e.p(i),this.T(t),this._$AH=e}}_$AC(e){let t=ee.get(e.strings);return void 0===t&&ee.set(e.strings,t=new oe(e)),t}k(e){H(this._$AH)||(this._$AH=[],this._$AR());const t=this._$AH;let i,s=0;for(const o of e)s===t.length?t.push(i=new ae(this.O(R()),this.O(R()),this,this.options)):i=t[s],i._$AI(o),s++;s<t.length&&(this._$AR(i&&i._$AB.nextSibling,s),t.length=s)}_$AR(e=this._$AA.nextSibling,t){var i;for(null===(i=this._$AP)||void 0===i||i.call(this,!1,!0,t);e!==this._$AB;){const t=j(e).nextSibling;j(e).remove(),e=t}}setConnected(e){var t;void 0===this._$AM&&(this._$Cv=e,null===(t=this._$AP)||void 0===t||t.call(this,e))}}class le{get tagName(){return this.element.tagName}get _$AU(){return this._$AM._$AU}constructor(e,t,i,s,o){this.type=1,this._$AH=Q,this._$AN=void 0,this.element=e,this.name=t,this._$AM=s,this.options=o,i.length>2||""!==i[0]||""!==i[1]?(this._$AH=Array(i.length-1).fill(new String),this.strings=i):this._$AH=Q}_$AI(e,t=this,i,s){const o=this.strings;let r=!1;if(void 0===o)e=re(this,e,t,0),r=!B(e)||e!==this._$AH&&e!==J,r&&(this._$AH=e);else{const s=e;let n,a;for(e=o[0],n=0;n<o.length-1;n++)a=re(this,s[i+n],t,n),a===J&&(a=this._$AH[n]),r||(r=!B(a)||a!==this._$AH[n]),a===Q?e=Q:e!==Q&&(e+=(null!=a?a:"")+o[n+1]),this._$AH[n]=a}r&&!s&&this.j(e)}j(e){e===Q?this.element.removeAttribute(this.name):this.element.setAttribute(this.name,null!=e?e:"")}}class de extends le{constructor(){super(...arguments),this.type=3}j(e){this.element[this.name]=e===Q?void 0:e}}class ce extends le{constructor(){super(...arguments),this.type=4}j(e){this.element.toggleAttribute(this.name,!!e&&e!==Q)}}class ue extends le{constructor(e,t,i,s,o){super(e,t,i,s,o),this.type=5}_$AI(e,t=this){var i;if((e=null!==(i=re(this,e,t,0))&&void 0!==i?i:Q)===J)return;const s=this._$AH,o=e===Q&&s!==Q||e.capture!==s.capture||e.once!==s.once||e.passive!==s.passive,r=e!==Q&&(s===Q||o);o&&this.element.removeEventListener(this.name,this,s),r&&this.element.addEventListener(this.name,this,e),this._$AH=e}handleEvent(e){var t,i;"function"==typeof this._$AH?this._$AH.call(null!==(i=null===(t=this.options)||void 0===t?void 0:t.host)&&void 0!==i?i:this.element,e):this._$AH.handleEvent(e)}}class pe{constructor(e,t,i){this.element=e,this.type=6,this._$AN=void 0,this._$AM=t,this.options=i}get _$AU(){return this._$AM._$AU}_$AI(e){re(this,e)}}const he={I:ae},ge=M.litHtmlPolyfillSupport;null==ge||ge(oe,ae),(null!==(s=M.litHtmlVersions)&&void 0!==s?s:M.litHtmlVersions=[]).push("3.3.3");const fe=globalThis;let _e=class extends E{constructor(){super(...arguments),this.renderOptions={host:this},this._$Do=void 0}createRenderRoot(){var e,t;const i=super.createRenderRoot();return null!==(e=(t=this.renderOptions).renderBefore)&&void 0!==e||(t.renderBefore=i.firstChild),i}update(e){const t=this.render();this.hasUpdated||(this.renderOptions.isConnected=this.isConnected),super.update(e),this._$Do=((e,t,i)=>{var s,o;const r=null!==(s=null==i?void 0:i.renderBefore)&&void 0!==s?s:t;let n=r._$litPart$;if(void 0===n){const e=null!==(o=null==i?void 0:i.renderBefore)&&void 0!==o?o:null;r._$litPart$=n=new ae(t.insertBefore(R(),e),e,void 0,null!=i?i:{})}return n._$AI(e),n})(t,this.renderRoot,this.renderOptions)}connectedCallback(){var e;super.connectedCallback(),null===(e=this._$Do)||void 0===e||e.setConnected(!0)}disconnectedCallback(){var e;super.disconnectedCallback(),null===(e=this._$Do)||void 0===e||e.setConnected(!1)}render(){return J}};_e._$litElement$=!0,_e.finalized=!0,null===(o=fe.litElementHydrateSupport)||void 0===o||o.call(fe,{LitElement:_e});const me=fe.litElementPolyfillSupport;null==me||me({LitElement:_e}),(null!==(r=fe.litElementVersions)&&void 0!==r?r:fe.litElementVersions=[]).push("4.2.2");const ve=["header","hero","split_now","loads","figures","timeline","footer"],ye={header:["full","minimal"],hero:["rings","gauge","curve","number"],split_now:["bar","flow"],loads:["bars","priorities","rings"],figures:["tiles","row","inline"],timeline:["strip","curve"],footer:["sentence","last_decision"]},be=["day_score","solar_use","objectives_met"],xe=["savings","avoidable_spill","grid_with_sun","budget","solar_used","production"],we={tiles:["savings","avoidable_spill","grid_with_sun","budget"],row:["savings","avoidable_spill","grid_with_sun"],inline:["savings","avoidable_spill","grid_with_sun"]},$e=["rings","cockpit","river","custom"],ke=["glass","auto"],Ae=["today","7d"],Se=["auto","en","es"],Ce={preset:"rings",theme:"glass",period:"today",language:"auto",animations:!0},Ee={rings:[{type:"header",style:"full"},{type:"hero",style:"rings"},{type:"split_now",style:"bar"},{type:"loads",style:"bars"},{type:"figures",style:"row"},{type:"footer",style:"sentence"}],cockpit:[{type:"header",style:"full"},{type:"hero",style:"gauge"},{type:"figures",style:"tiles"},{type:"loads",style:"priorities"},{type:"timeline",style:"strip"},{type:"footer",style:"last_decision"}],river:[{type:"header",style:"full"},{type:"hero",style:"curve"},{type:"loads",style:"rings"},{type:"split_now",style:"flow"},{type:"figures",style:"inline"},{type:"footer",style:"sentence"}]},Me=new Set(["type","entry_id","title","preset","theme","period","language","animations","sections","view_layout","grid_options","layout_options","visibility"]),je={header:[],hero:["metric"],split_now:[],loads:["loads"],figures:["figures"],timeline:[],footer:[]};function ze(e){return"object"==typeof e&&null!==e&&!Array.isArray(e)}function Oe(e,t){const i=e.type,s={type:i,style:ye[i][0]};"string"==typeof e.style&&ye[i].includes(e.style)?s.style=e.style:void 0!==e.style&&t.push({code:"unknown_style",where:`${i}.style`}),!0===e.hidden&&(s.hidden=!0);for(const s of Object.keys(e))"type"!==s&&"style"!==s&&"hidden"!==s&&(je[i].includes(s)||t.push({code:"unknown_key",where:`${i}.${s}`}));if("hero"===i&&void 0!==e.metric&&(be.includes(e.metric)?s.metric=e.metric:t.push({code:"unknown_value",where:"hero.metric"})),"loads"===i&&void 0!==e.loads&&(Array.isArray(e.loads)?s.loads=e.loads.filter(e=>"string"==typeof e):t.push({code:"unknown_value",where:"loads.loads"})),"figures"===i&&void 0!==e.figures)if(Array.isArray(e.figures)){const i=[];for(const s of e.figures)xe.includes(s)?i.includes(s)||i.push(s):t.push({code:"unknown_value",where:`figures.${String(s)}`});s.figures=i}else t.push({code:"unknown_value",where:"figures.figures"});return s}function Pe(e){const t=ze(e)?e:{},i=[];for(const e of Object.keys(t))Me.has(e)||i.push({code:"unknown_key",where:e});for(const[e,s]of[["theme",ke],["period",Ae],["language",Se],["preset",$e]])void 0===t[e]||s.includes(t[e])||i.push({code:"unknown_value",where:e});const s=$e.includes(t.preset)?t.preset:Array.isArray(t.sections)?"custom":"rings";let o=[];if("custom"!==s)o=Ee[s].map(e=>({...e}));else if(Array.isArray(t.sections))for(const e of t.sections)ze(e)&&ve.includes(e.type)?o.some(t=>t.type===e.type)?i.push({code:"duplicate_section",where:String(e.type)}):o.push(Oe(e,i)):i.push({code:"unknown_section",where:ze(e)?String(e.type):String(e)});const r=o.find(e=>"hero"===e.type),n=o.find(e=>"timeline"===e.type);r&&n&&"curve"===r.style&&!r.hidden&&"curve"===n.style&&(n.style="strip",i.push({code:"curve_twice",where:"timeline.style"}));return{preset:s,sections:[...o,...ve.filter(e=>!o.some(t=>t.type===e)).map(e=>({type:e,style:ye[e][0],hidden:!0}))],warnings:i}}function Ne(e){return!e.hidden}function Ue(e){return e.figures||we[e.style]||we.row}function Te(e){const t={type:e.type,style:e.style};return e.hidden&&(t.hidden=!0),"hero"===e.type&&e.metric&&"day_score"!==e.metric&&(t.metric=e.metric),"loads"===e.type&&e.loads&&(t.loads=[...e.loads]),"figures"===e.type&&e.figures&&(t.figures=[...e.figures]),t}function Fe(e,t,i){const s={...e};let o=t;return"custom"===o||function(e,t){const i=e=>JSON.stringify(e.filter(e=>!e.hidden).map(Te));return i(e)===i(t)}(i,Ee[o])||(o="custom"),delete s.sections,delete s.preset,o!==Ce.preset&&(s.preset=o),"custom"===o&&(s.sections=i.map(Te).filter(e=>!e.hidden||Object.keys(e).length>3||e.style!==ye[e.type][0])),s}const Re=new Set(["unknown","unavailable","","none"]);function Be(e,t){const i={type:"solarsplit/day"};return t&&(i.entry_id=t),e.callWS(i)}function He(e,t){if(!e||!t)return;const i=e.states[t];return i&&!Re.has(i.state)?i:void 0}function Le(e){if(null==e||""===e)return null;const t=Number(e);return Number.isFinite(t)?t:null}function qe(e,t){const i=He(e,t);return i?Le(i.state):null}function We(e){if("string"!=typeof e||!e)return null;const t=Date.parse(e);return Number.isFinite(t)?t:null}function De(e,t,i){return Math.min(Math.max(e,t),i)}function Ie(e){const t=e.filter(e=>"number"==typeof e&&Number.isFinite(e));return t.length?t.reduce((e,t)=>e+t,0)/t.length:null}const Ve={loading:"Loading SolarSplit…",error:"SolarSplit is not available",error_hint:"Check that the integration is set up and loaded.",render_error:"SolarSplit could not draw this card",nothing:"Every section is hidden. Add one in the editor.",title:"Surplus",shadow:"Shadow mode",header_line:"{budget} free · {assigned} assigned",header_assigned:"{assigned} assigned",metric_day_score:"Day score",metric_solar_use:"Solar use",metric_objectives_met:"Objectives met",metric_no_grid:"No grid",metric_objectives_short:"Objectives",metric_solar_use_short:"Solar use",no_data_yet:"No data yet",period_today:"today",period_7d:"7-day mean",vs_average:"{arrow} {points} pts vs 7-day mean",vs_average_one:"{arrow} 1 pt vs 7-day mean",same_as_average:"Same as the 7-day mean",today_value:"Today {value}",grid_from_now:"{power} from the grid now",grid_to_now:"{power} to the grid now",timeline_title:"Surplus today",now:"Now",legend_avoidable:"Avoidable spill",legend_exported:"Exported",legend_grid:"Grid",tip_production:"Production",tip_from_grid:"From the grid",tip_to_grid:"To the grid",tip_none:"No data",chart_label:"Surplus of the day, every 15 minutes. Use the left and right arrow keys to read each time.",flow_sun:"Surplus",split_title:"Surplus now",split_free:"Free",split_none:"No surplus to share now",loads_title:"Loads",priority:"Priority {priority}",objective_hours:"{done} / {minimum} h",objective_urgency:"No urgency {value}",objective_request:"Request met {value}",objective_none_request:"No request",objective_met:"Met",objective_final:"final",objective_blocked:"blocked",solar_today:"{energy} kWh solar today",dot_running:"Running",dot_waiting:"Waiting",dot_blocked:"Blocked",dot_idle:"No request",dot_off:"Off",figures_title:"Figures",figure_savings:"Savings",figure_avoidable_spill:"Avoidable spill",figure_grid_with_sun:"Grid with sun",figure_budget:"Budget now",figure_solar_used:"Solar used",figure_production:"Production",detail_of_exported:"of {energy} kWh exported",detail_managed_loads:"taken by managed loads",detail_assigned:"{power} assigned",detail_of_produced:"of {energy} kWh produced",detail_now:"now",footer_paused:"Paused: the master switch is off and every load stays as it is.",footer_zero_injection:"Zero injection detected: nothing is switched until the export is allowed again.",footer_no_solar:"No solar production: nothing to share until the sun is back.",footer_no_solar_fill:"No solar production. {load} runs from the grid to meet its minimum hours.",footer_unknown:"Waiting for the first data from SolarSplit.",footer_sharing:"Sharing {power} of surplus: {loads}.",footer_free:"{power} of surplus is free.",footer_no_surplus:"No surplus right now: the house uses everything the sun gives.",footer_waits:"{load} waits: {reason}.",footer_blocked:"{load} is blocked: {reason}.",footer_all_met:"Every objective of today is met.",footer_shadow:"Shadow mode: nothing is switched for real.",footer_last:"Last change {ago}: {load} ({action}).",load_power:"{load} {power}",last_decision:"Last decision",last_none:"No switch yet",last_line:"{action} · {load}",simulated:"simulated",ago_now:"just now",ago_minutes:"{minutes} min ago",ago_hours:"{hours} h ago",ago_days:"{days} d ago",ed_entry:"Integration",ed_only_entry:"(the only one)",ed_title:"Title",ed_preset:"Preset",ed_preset_rings:"Rings",ed_preset_cockpit:"Cockpit",ed_preset_river:"River",ed_preset_custom:"Custom",ed_sections:"Sections",ed_sections_hint:"Drag to reorder, or use the arrow keys on the handle.",ed_hidden:"Hidden sections",ed_add:"Add {name}",ed_move:"Move {name}",ed_hide:"Hide {name}",ed_expand:"Options of {name}",ed_collapse:"Close the options of {name}",ed_style:"Style",ed_metric:"Figure in the centre",ed_loads:"Loads",ed_loads_all:"All with something to show",ed_loads_none:"No loads found",ed_figures:"Figures",ed_count:"{count} of {total}",ed_appearance:"Appearance",ed_theme:"Theme",ed_theme_glass:"Glass (dark)",ed_theme_auto:"Home Assistant theme",ed_period:"Figures of",ed_period_today:"Today",ed_period_7d:"7-day mean",ed_language:"Language",ed_language_auto:"Automatic",ed_language_en:"English",ed_language_es:"Spanish",ed_animations:"Animations",ed_on:"On",ed_off:"Off",ed_warnings:"Ignored in the YAML",warn_unknown_key:"Unknown option: {where}",warn_unknown_section:"Unknown section: {where}",warn_duplicate_section:"Section listed twice: {where}",warn_unknown_style:"Unknown style: {where}",warn_unknown_value:"Unknown value: {where}",warn_curve_twice:"The curve is already the hero: the timeline uses the strip",section_header:"Header",section_hero:"Hero",section_split_now:"Surplus now",section_loads:"Loads",section_figures:"Figures",section_timeline:"Timeline",section_footer:"Footer",style_full:"Full",style_minimal:"Minimal",style_rings:"Rings",style_gauge:"Gauge",style_curve:"Curve",style_number:"Number",style_bar:"Bar",style_flow:"Flow",style_bars:"Bars",style_priorities:"Priorities",style_tiles:"Tiles",style_row:"Row",style_inline:"Inline",style_strip:"Strip",style_sentence:"Sentence",style_last_decision:"Last decision",card_description:"How well the surplus is used: day score, split now, loads and objectives.",reason_paused:"Paused",reason_settling:"Waiting for the last change to settle",reason_steady:"No change needed",reason_fits:"Fits in the surplus",reason_no_budget:"Not enough surplus",reason_waiting_higher:"Waiting for higher priority loads",reason_not_eligible:"Usage condition not met",reason_min_on_time:"Minimum on time",reason_min_off_time:"Minimum off time",reason_on_delay:"Switch-on delay",reason_off_delay:"Switch-off delay",reason_manual:"Changed manually",reason_unmanaged:"Not managed",reason_unavailable:"Unavailable",reason_global_condition:"Global condition off",reason_variable:"Regulated externally",reason_global_shutdown:"Global condition off: switching off",reason_grid_unknown:"Grid reading missing or frozen",reason_mode_unknown:"Zero-injection entity unknown",reason_global_unknown:"Global condition unknown",reason_condition_unknown:"Usage condition unknown",reason_switched_off:"Switched off externally",reason_external:"Regulated by the device outside its automatic mode",reason_full_power:"Full power: nothing ahead of it",reason_limited:"Limited to what the self-regulating loads ahead leave",reason_target_reached:"Daily target reached",reason_waiting_request:"Waiting for a request",reason_out_of_season:"Out of season",reason_season_unknown:"Season unknown",reason_grid_fill:"Filling the minimum from the grid (cheapest hours)",reason_grid_fill_no_price:"Filling the minimum from the grid (no prices: last hours)",reason_grid_limit:"Grid fill would exceed the contracted power",reason_no_solar:"No solar production: left as it is",reason_maintenance:"Maintenance: nothing is switched",reason_source_change:"Grid sensor changed: waiting for the smoothing window",reason_grid_feed:"Follows the real grid: nothing reserved ahead of it",reason_grid_feed_reserved:"Follows the virtual grid: surplus reserved for the loads ahead",state_on:"On",state_off:"Off",state_waiting:"Waiting",state_blocked:"Blocked",state_manual:"Manual",state_unmanaged:"Not managed",state_unavailable:"Unavailable",state_external:"External",mode_normal:"Normal",mode_zero_injection:"Zero injection",mode_paused:"Paused",mode_no_solar:"No solar production",action_none:"None",action_turn_on:"Switch on",action_turn_off:"Switch off"},Ge={loading:"Cargando SolarSplit…",error:"SolarSplit no está disponible",error_hint:"Comprueba que la integración está configurada y cargada.",render_error:"SolarSplit no ha podido dibujar esta tarjeta",nothing:"Todas las secciones están ocultas. Añade alguna en el editor.",title:"Excedentes",shadow:"Modo sombra",header_line:"{budget} libres · {assigned} asignados",header_assigned:"{assigned} asignados",metric_day_score:"Puntuación del día",metric_solar_use:"Aprovechamiento solar",metric_objectives_met:"Objetivos cumplidos",metric_no_grid:"Sin red",metric_objectives_short:"Objetivos",metric_solar_use_short:"Uso solar",no_data_yet:"Sin datos todavía",period_today:"hoy",period_7d:"media de 7 días",vs_average:"{arrow} {points} puntos frente a la media de 7 días",vs_average_one:"{arrow} 1 punto frente a la media de 7 días",same_as_average:"Igual que la media de 7 días",today_value:"Hoy {value}",grid_from_now:"{power} de la red ahora",grid_to_now:"{power} a la red ahora",timeline_title:"Excedente de hoy",now:"Ahora",legend_avoidable:"Vertido evitable",legend_exported:"Vertido",legend_grid:"Red",tip_production:"Producción",tip_from_grid:"De la red",tip_to_grid:"A la red",tip_none:"Sin datos",chart_label:"Excedente del día, cada 15 minutos. Usa las flechas izquierda y derecha para leer cada hora.",flow_sun:"Excedente",split_title:"Excedente ahora",split_free:"Libre",split_none:"Ahora no hay excedente que repartir",loads_title:"Cargas",priority:"Prioridad {priority}",objective_hours:"{done} / {minimum} h",objective_urgency:"Sin urgencia {value}",objective_request:"Petición atendida {value}",objective_none_request:"Sin petición",objective_met:"Cumplido",objective_final:"final",objective_blocked:"bloqueada",solar_today:"{energy} kWh solares hoy",dot_running:"En marcha",dot_waiting:"Esperando",dot_blocked:"Bloqueada",dot_idle:"Sin petición",dot_off:"Apagada",figures_title:"Cifras",figure_savings:"Ahorro",figure_avoidable_spill:"Vertido evitable",figure_grid_with_sun:"Red con sol",figure_budget:"Presupuesto ahora",figure_solar_used:"Solar aprovechada",figure_production:"Producción",detail_of_exported:"de {energy} kWh vertidos",detail_managed_loads:"de las cargas gestionadas",detail_assigned:"{power} asignados",detail_of_produced:"de {energy} kWh producidos",detail_now:"ahora",footer_paused:"En pausa: el interruptor general está apagado y cada carga se queda como está.",footer_zero_injection:"Inyección cero detectada: no se cambia nada hasta que se pueda verter de nuevo.",footer_no_solar:"Sin producción solar: no hay nada que repartir hasta que vuelva el sol.",footer_no_solar_fill:"Sin producción solar. {load} funciona con red para completar sus horas mínimas.",footer_unknown:"Esperando los primeros datos de SolarSplit.",footer_sharing:"Repartiendo {power} de excedente: {loads}.",footer_free:"Hay {power} de excedente libre.",footer_no_surplus:"Ahora no hay excedente: la casa consume todo lo que da el sol.",footer_waits:"{load} espera: {reason}.",footer_blocked:"{load} está bloqueada: {reason}.",footer_all_met:"Todos los objetivos de hoy están cumplidos.",footer_shadow:"Modo sombra: no se enciende ni se apaga nada de verdad.",footer_last:"Último cambio {ago}: {load} ({action}).",load_power:"{load} {power}",last_decision:"Última decisión",last_none:"Todavía ningún cambio",last_line:"{action} · {load}",simulated:"simulada",ago_now:"ahora mismo",ago_minutes:"hace {minutes} min",ago_hours:"hace {hours} h",ago_days:"hace {days} d",ed_entry:"Integración",ed_only_entry:"(la única)",ed_title:"Título",ed_preset:"Preset",ed_preset_rings:"Anillos",ed_preset_cockpit:"Cabina",ed_preset_river:"Río",ed_preset_custom:"Personalizado",ed_sections:"Secciones",ed_sections_hint:"Arrastra para ordenar, o usa las flechas del teclado sobre el asa.",ed_hidden:"Secciones ocultas",ed_add:"Añadir {name}",ed_move:"Mover {name}",ed_hide:"Ocultar {name}",ed_expand:"Opciones de {name}",ed_collapse:"Cerrar las opciones de {name}",ed_style:"Estilo",ed_metric:"Cifra central",ed_loads:"Cargas",ed_loads_all:"Todas las que tengan algo que mostrar",ed_loads_none:"No se han encontrado cargas",ed_figures:"Cifras",ed_count:"{count} de {total}",ed_appearance:"Apariencia",ed_theme:"Tema",ed_theme_glass:"Cristal (oscuro)",ed_theme_auto:"Tema de Home Assistant",ed_period:"Cifras de",ed_period_today:"Hoy",ed_period_7d:"Media de 7 días",ed_language:"Idioma",ed_language_auto:"Automático",ed_language_en:"Inglés",ed_language_es:"Español",ed_animations:"Animaciones",ed_on:"Sí",ed_off:"No",ed_warnings:"Ignorado en el YAML",warn_unknown_key:"Opción desconocida: {where}",warn_unknown_section:"Sección desconocida: {where}",warn_duplicate_section:"Sección repetida: {where}",warn_unknown_style:"Estilo desconocido: {where}",warn_unknown_value:"Valor desconocido: {where}",warn_curve_twice:"La curva ya es el hero: la línea de tiempo usa la franja",section_header:"Cabecera",section_hero:"Hero",section_split_now:"Excedente ahora",section_loads:"Cargas",section_figures:"Cifras",section_timeline:"Línea de tiempo",section_footer:"Pie",style_full:"Completa",style_minimal:"Mínima",style_rings:"Anillos",style_gauge:"Medidor",style_curve:"Curva",style_number:"Número",style_bar:"Barra",style_flow:"Flujo",style_bars:"Barras",style_priorities:"Prioridades",style_tiles:"Baldosas",style_row:"Fila",style_inline:"En línea",style_strip:"Franja",style_sentence:"Frase",style_last_decision:"Última decisión",card_description:"Cómo se aprovecha el excedente: puntuación del día, reparto ahora, cargas y objetivos.",reason_paused:"En pausa",reason_settling:"Esperando a que se asiente el último cambio",reason_steady:"Sin cambios",reason_fits:"Cabe en el excedente",reason_no_budget:"Excedente insuficiente",reason_waiting_higher:"Esperando a cargas de más prioridad",reason_not_eligible:"Condición de uso no cumplida",reason_min_on_time:"Tiempo mínimo encendida",reason_min_off_time:"Tiempo mínimo apagada",reason_on_delay:"Retardo de encendido",reason_off_delay:"Retardo de apagado",reason_manual:"Cambiada a mano",reason_unmanaged:"No gestionada",reason_unavailable:"No disponible",reason_global_condition:"Condición global apagada",reason_variable:"Regulada externamente",reason_global_shutdown:"Condición global apagada: se apaga",reason_grid_unknown:"Lectura de red ausente o congelada",reason_mode_unknown:"Entidad de inyección cero desconocida",reason_global_unknown:"Condición global desconocida",reason_condition_unknown:"Condición de uso desconocida",reason_switched_off:"Apagada desde fuera",reason_external:"Regulada por el dispositivo fuera de su modo automático",reason_full_power:"Potencia máxima: nada por delante",reason_limited:"Limitada a lo que dejan las cargas anteriores que se regulan solas",reason_target_reached:"Objetivo diario cumplido",reason_waiting_request:"Esperando una petición",reason_out_of_season:"Fuera de temporada",reason_season_unknown:"Temporada desconocida",reason_grid_fill:"Completando el mínimo con red (horas más baratas)",reason_grid_fill_no_price:"Completando el mínimo con red (sin precios: últimas horas)",reason_grid_limit:"El llenado con red superaría la potencia contratada",reason_no_solar:"Sin producción solar: se deja como está",reason_maintenance:"Mantenimiento: no se enciende ni se apaga nada",reason_source_change:"Cambio de sensor de red: esperando la ventana de suavizado",reason_grid_feed:"Sigue la red real: nada reservado por delante",reason_grid_feed_reserved:"Sigue la red virtual: excedente reservado para las cargas de delante",state_on:"Encendida",state_off:"Apagada",state_waiting:"Esperando",state_blocked:"Bloqueada",state_manual:"Manual",state_unmanaged:"No gestionada",state_unavailable:"No disponible",state_external:"Externa",mode_normal:"Normal",mode_zero_injection:"Inyección cero",mode_paused:"En pausa",mode_no_solar:"Sin sol",action_none:"Ninguna",action_turn_on:"Encender",action_turn_off:"Apagar"};function Xe(e){const t=(e||"").toLowerCase();return t.startsWith("es")||t.startsWith("en")}function Ze(e){return e.toLowerCase().startsWith("es")}function Ye(e){return e&&(e.locale&&e.locale.language||e.language)||void 0}function Ke(e,t){if("es"===t||"en"===t)return t;const i=Ye(e);if(Xe(i))return i;const s=e&&e.config?e.config.language:void 0;return Xe(s)?s:"en"}function Je(e,t,i={}){let s=(Ze(e)?Ge:Ve)[t]||Ve[t]||t;for(const e of Object.keys(i))s=s.split(`{${e}}`).join(String(i[e]));return s}function Qe(e,t,i){if(!i)return"—";const s=`${t}_${i}`;return function(e){return Object.prototype.hasOwnProperty.call(Ve,e)}(s)?Je(e,s):i}function et(e,t,i=0){if(null==t||!Number.isFinite(t))return"—";const[s,o]=Math.abs(t).toFixed(i).split("."),r=Ze(e),n=s.length>(r?4:3)?s.replace(/\B(?=(\d{3})+(?!\d))/g,r?".":","):s;return(t<0&&0!==Number(Math.abs(t).toFixed(i))?"−":"")+n+(o?(r?",":".")+o:"")}function tt(e,t){return null!=t&&Number.isFinite(t)?Math.abs(t)>=1e4?`${et(e,t/1e3,1)} kW`:`${et(e,Math.round(t))} W`:"—"}function it(e,t){return null!=t&&Number.isFinite(t)?`${et(e,Math.round(t))} %`:"—"}function st(e,t){const i=e&&e.locale?e.locale.time_format:void 0;if("12"===i)return!0;if("24"===i)return!1;try{const e="system"===i?void 0:t,s=new Intl.DateTimeFormat(e,{hour:"numeric"}).resolvedOptions();if("boolean"==typeof s.hour12)return s.hour12}catch(e){}return!Ze(t)}function ot(e,t,i){const s=Math.max(0,Math.floor((i-t)/6e4));if(s<1)return Je(e,"ago_now");if(s<60)return Je(e,"ago_minutes",{minutes:s});const o=Math.floor(s/60);return o<48?Je(e,"ago_hours",{hours:o}):Je(e,"ago_days",{days:Math.floor(o/24)})}const rt=30;function nt(e,t){const i=e.reduce((e,t)=>e+t.seconds,0);return i<=0?0:e.reduce((e,i)=>e+t(i)*i.seconds,0)/i}function at(e){const t=[];return e.buckets.forEach((i,s)=>{const o=function(e,t){if(!t.known)return[];const i=e.loads.filter(e=>t.loads[e]>=rt).map(e=>`load:${e}`);return t.avoidable>=rt&&i.push("avoidable"),t.import>=rt&&i.push("grid"),i}(e,i),r=t[t.length-1];r&&r.kinds.join()===o.join()?r.count+=1:t.push({kinds:o,first:s,count:1})}),t}const lt=new Set(["on","off","waiting","blocked"]);function dt(e,t){return null===e||null===t||e+t<=0?null:100*(1-t/(e+t))}function ct(e,t,i){const s=t.entities||{},o=t=>He(e,s[t]),r=e.states[s.day_score]&&e.states[s.day_score].attributes.history||[],n="7d"===i,a=t=>{const i=e.states[s[t]],o=qe(e,s[t]),r=i?Le(i.attributes.average_7d):null;return{value:n?r:o,today:o,average:r,entity:s[t]}},l=(t,i,o,a=(t=>Boolean(s[t]&&e.states[s[t]]))(t))=>({value:n?Ie(r.map(e=>Le(e[i]))):o,available:a,entity:s[t]}),d=o("solar_used_today"),c=o("avoidable_spill_today"),u=qe(e,s.solar_used_today),p=qe(e,s.grid_with_sun_today),h=d?Le(d.attributes.production):null,g=dt(u,p),f=Ie(r.map(e=>dt(Le(e.solar_used),Le(e.grid_with_sun)))),_=e.states[s.savings_today],m=e.states[s.objectives_met]&&e.states[s.objectives_met].attributes.loads||d&&d.attributes.loads||{},v=(t.managed_loads||[]).map(t=>{const i=He(e,t.entities.load_state),s=He(e,t.entities.load_reason),o=He(e,t.entities.objective_pending),r=m[t.name]||{},n=r.objective,a=n?{type:n.type,value:Le(n.value),counted:!0===n.counted,excluded:n.excluded||null,blocked:!0===n.blocked,final:!0===n.final,done:o?Le(o.attributes.done):null,minimum:o?Le(o.attributes.minimum):null}:null,l=i?Le(i.attributes.power):null,d=i?i.state:null;return{id:t.id,name:t.name,state:d,reason:s?s.state:null,power:l,priority:i?Le(i.attributes.effective_priority):null,objective:a,solar:Le(r.solar_kwh),entity:t.entities.load_state,managed:null!==d&&lt.has(d),running:("on"===d||"waiting"===d)&&null!==l&&l>0,tone:"c3"}});v.sort((e,t)=>(null===e.priority?999:e.priority)-(null===t.priority?999:t.priority)),v.forEach((e,t)=>e.tone=`c${Math.min(t,3)}`);const y=e.states[s.last_decision],b=y?y.attributes:{},x=b.last_action?{action:String(b.last_action),load:b.last_load||null,reason:b.last_reason||null,time:We(b.last_time),shadow:!0===b.last_shadow}:null,w=qe(e,s.budget),$=qe(e,s.assigned_power),k=o("mode"),A=o("budget"),S=A?Le(A.attributes.grid_import):null,C=A?Le(A.attributes.grid_export):null;return{period:i,mode:k?k.state:null,shadow:!0===b.shadow,budget:w,assigned:$,free:null===w?null:Math.max(w-($||0),0),grid:null===S&&null===C?null:(S||0)-(C||0),metrics:{day_score:a("day_score"),solar_use:a("solar_use"),objectives_met:a("objectives_met"),no_grid:{value:n?f:g,today:g,average:f,entity:s.grid_with_sun_today}},solarUsed:l("solar_used_today","solar_used",u),avoidableSpill:l("avoidable_spill_today","spill_avoidable",qe(e,s.avoidable_spill_today)),gridWithSun:l("grid_with_sun_today","grid_with_sun",p),production:l("solar_used_today","production",h,null!==h||r.some(e=>null!==Le(e.production))),savings:l("savings_today","savings",qe(e,s.savings_today)),spillTotal:n?Ie(r.map(e=>Le(e.spill_total))):c?Le(c.attributes.spill_total):null,currency:_&&_.attributes.unit_of_measurement||e.config&&e.config.currency||"",loads:v,last:x,lastEntity:s.last_decision,budgetEntity:s.budget,modeEntity:s.mode}}function ut(e){return!!e.managed&&(null!==e.objective||e.running||null!==e.solar&&e.solar>0)}function pt(e,t,i=!1){return t?e.loads.filter(e=>t.includes(e.id)||t.includes(e.name)):e.loads.filter(i?e=>e.managed:ut)}const ht=1e3,gt=300;function ft(e){return e.toFixed(1)}function _t(e,t){let i=`${t?"M":"L"}${ft(e[0][0])} ${ft(e[0][1])}`;for(let t=1;t<e.length;t+=1){const[s,o]=e[t-1],[r,n]=e[t],a=ft((s+r)/2);i+=`C${a} ${ft(o)} ${a} ${ft(n)} ${ft(r)} ${ft(n)}`}return i}function mt(e,t){return`${_t(e,!0)}${_t(t.slice().reverse(),!1)}Z`}function vt(e,t){const i=e.model.loads.find(e=>e.id===t);return i?i.tone:"c3"}function yt(e,t,i){const s=e.model.loads.find(e=>e.id===i);return s?s.name:t.names[i]||i}function bt(e,t){return De((t-e.from)/(e.to-e.from)*100,0,100)}function xt(e,t){const i=[];for(let e=Math.ceil(t.from/60);60*e<=t.to;e+=1)e%3==0&&i.push(e);return Y`<div class="hours" aria-hidden="true">
    ${i.map(i=>{const s=bt(t,60*i);return Y`<span class=${s<4?"first":s>96?"last":""} style="left:${s.toFixed(2)}%">${function(e,t){const i=t%24;return e?`${i%12||12} ${i<12?"AM":"PM"}`:String(i).padStart(2,"0")}(e.hour12,i)}</span>`})}
  </div>`}function wt(e,t,i){const s=e.probe&&e.probe.key===i?e.probe:null,o=s?t.buckets[s.index]:void 0,r=s?(s.index+.5)/t.buckets.length*100:0;return Y`${null===t.now?Q:Y`<div
          class="now ${bt(t,t.now)>86?"flip":""}"
          style="left:${bt(t,t.now).toFixed(2)}%"
          data-now
        >
          <span>${Je(e.lang,"now")}</span>
        </div>`}
    ${o?Y`<div class="cursor" style="left:${r.toFixed(2)}%"></div>`:Q}
    <div
      class="tip ${o?"shown":""} ${r>50?"left":""}"
      style="left:${r.toFixed(2)}%"
      role="status"
      aria-live="polite"
      data-tip
    >
      ${o?Y`<b>${function(e,t){const i=Math.floor(t/60)%24,s=String(Math.floor(t%60)).padStart(2,"0");return e?`${i%12||12}:${s} ${i<12?"AM":"PM"}`:`${String(i).padStart(2,"0")}:${s}`}(e.hour12,o.start)}</b>
            ${function(e,t,i){const{lang:s}=e;if(!i.known)return[{tone:"",name:Je(s,"tip_none"),value:""}];const o=[{tone:"sunline",name:Je(s,"tip_production"),value:tt(s,i.production)},i.export>i.import?{tone:"",name:Je(s,"tip_to_grid"),value:tt(s,i.export)}:{tone:"gridc",name:Je(s,"tip_from_grid"),value:tt(s,i.import)}];for(const r of t.loads)i.loads[r]>=1&&o.push({tone:vt(e,r),name:yt(e,t,r),value:tt(s,i.loads[r])});return i.avoidable>=1&&o.push({tone:"hatch",name:Je(s,"legend_avoidable"),value:tt(s,i.avoidable)}),o}(e,t,o).map(e=>Y`<div class="trow">
                  <i class=${e.tone}></i> <span>${e.name}</span> <span class="w">${e.value}</span>
                </div>`)}`:Q}
    </div>`}function $t(e,t,i){const s=t.buckets.length,o=()=>e.probe&&e.probe.key===i?e.probe.index:-1,r=()=>{const e=function(e,t){return null===t||t<e.from||t>e.to?-1:Math.min(Math.floor((t-e.from)/15),e.buckets.length-1)}(t,t.now);if(e>=0)return e;for(let e=s-1;e>=0;e-=1)if(t.buckets[e].known)return e;return 0};return{pointer:t=>{const o=t.currentTarget.getBoundingClientRect();if(!o.width)return;const r=De(Math.floor((t.clientX-o.left)/o.width*s),0,s-1);e.setProbe({key:i,index:r})},leave:()=>e.setProbe(null),focus:()=>{o()<0&&e.setProbe({key:i,index:r()})},keydown:t=>{const n=o()<0?r():o();let a=n;if("ArrowLeft"===t.key)a=n-1;else if("ArrowRight"===t.key)a=n+1;else if("Home"===t.key)a=0;else{if("End"!==t.key)return"Escape"===t.key?void e.setProbe(null):void 0;a=s-1}t.preventDefault(),e.setProbe({key:i,index:De(a,0,s-1)})}}}function kt(e,t,i,s,o){const r=$t(e,t,i);return Y`<div class="chart">
    <div
      class="plot ${s}"
      role="group"
      tabindex="0"
      aria-label=${Je(e.lang,"chart_label")}
      data-plot=${i}
      @pointerdown=${r.pointer}
      @pointermove=${r.pointer}
      @pointerleave=${r.leave}
      @focus=${r.focus}
      @blur=${r.leave}
      @keydown=${r.keydown}
    >
      ${o} ${wt(e,t,i)}
    </div>
    ${xt(e,t)}
  </div>`}function At(e,t,i){const{lang:s}=e,o=t.loads.map(i=>[vt(e,i),yt(e,t,i)]);return t.avoidable&&o.push(["hatch",Je(s,"legend_avoidable")]),i&&t.exported&&o.push(["spill",Je(s,"legend_exported")]),t.grid&&o.push(["gridc",Je(s,"legend_grid")]),o.length?Y`<div class="keys chart-keys">
    ${o.map(([e,t])=>Y`<div class="key" data-key=${t}><span class="dot sq ${e}"></span><span class="ellipsis">${t}</span></div>`)}
  </div>`:Q}function St(e,t,i,s){const o=t.buckets.length,r=t.grid?240:294,n=(r-14)/Math.max(t.peak,300),a=gt-r-4,l=null===t.now?null:bt(t,t.now)/100*ht,d=t.loads,c=[],u=[];let p=0;for(;p<o;){if(!t.buckets[p].known){p+=1;continue}let s=p;for(;s+1<o&&t.buckets[s+1].known;)s+=1;const h=t.buckets.slice(p,s+1),g=e=>(p+e+.5)/o*ht,f=p/o*ht;let _=(s+1)/o*ht;null!==l&&l<_&&(_=Math.max(l,g(h.length-1)));const m=[f,...h.map((e,t)=>g(t)),_],v=[h[0],...h,h[h.length-1]],y=e=>v.map((t,i)=>[m[i],r-e(t)*n]),b=e=>t=>d.slice(0,e).reduce((e,i)=>e+(t.taken[i]||0),0),x=b(d.length);let w=y(()=>0);d.forEach((t,i)=>{const s=y(b(i+1));c.push(K`<path class="area ${vt(e,t)}" d=${mt(s,w)}></path>`),w=s});const $=y(e=>x(e)+e.avoidable),k=y(e=>Math.max(e.surplus,x(e)+e.avoidable));if(t.exported&&c.push(K`<path class="area spill" d=${mt(k,$)}></path>`),t.avoidable&&c.push(K`<path class="area avoid" d=${mt($,w)}></path>
        <path d=${mt($,w)} fill="url(#ss-hatch-${i})"></path>`),t.grid){const e=y(()=>0).map(([e],t)=>[e,r+Math.min(v[t].import*n,a)]);c.push(K`<path class="area gridc" d=${mt(y(()=>0),e)}></path>`)}const A=k.map(([,e])=>e<r-.5),S=A.indexOf(!0);S>=0&&u.push(_t(k.slice(Math.max(S-1,0),A.lastIndexOf(!0)+2),!0)),p=s+1}return kt(e,t,i,`curve ${s}`,Y`<svg viewBox="0 0 ${ht} ${gt}" preserveAspectRatio="none" aria-hidden="true">
      <defs>
        <pattern
          id="ss-hatch-${i}"
          width="14"
          height="14"
          patternUnits="userSpaceOnUse"
          patternTransform="rotate(40)"
        >
          <rect class="hatch-ink" width="6" height="14"></rect>
        </pattern>
      </defs>
      ${c}
      <path class="axis" d="M0 ${ft(r)}H${ht}"></path>
      ${u.map(e=>K`<path class="surplus" d=${e}></path>`)}
    </svg>`)}function Ct(e){"Enter"!==e.key&&" "!==e.key||(e.preventDefault(),e.currentTarget.click())}function Et(e,t,i,s,o){return t?Y`<div
    class=${i}
    role="button"
    tabindex="0"
    aria-label=${s}
    @click=${()=>e.open(t)}
    @keydown=${Ct}
  >
    ${o}
  </div>`:Y`<div class=${i}>${o}</div>`}const Mt=Y`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round">
    <circle cx="12" cy="9" r="3.6" fill="currentColor" stroke="none"></circle>
    <path d="M12 2.2v1.6M5.6 4.6l1.1 1.1M18.4 4.6l-1.1 1.1M3.2 10h1.6M19.2 10h1.6"></path>
    <path d="M12 15v6.3M12 15c0 2.6-2 3.7-5 3.7V21.3M12 15c0 2.6 2 3.7 5 3.7V21.3" stroke-linejoin="round"></path>
  </svg>`,jt=Y`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round">
    <circle cx="12" cy="12" r="9"></circle>
    <path d="M12 11v5.5M12 7.6v.1"></path>
  </svg>`,zt=Y`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round">
    <circle cx="12" cy="12" r="4.2" fill="currentColor" stroke="none"></circle>
    <path d="M12 2.5v2.2M12 19.300v2.2M2.5 12h2.2M19.3 12h2.2M5.3 5.300l1.5 1.500M17.2 17.200l1.5 1.500M5.3 18.700l1.5-1.500M17.2 6.800l1.5-1.5"></path>
  </svg>`,Ot=Y`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
    <path d="M4 12h15M13.5 6.500L19 12l-5.5 5.5"></path>
  </svg>`,Pt=Y`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round">
    <circle cx="12" cy="12" r="9"></circle>
    <path d="M12 7v5l3.2 2"></path>
  </svg>`;function Nt(e){return"normal"===e.mode?"ok":"no_solar"===e.mode||null===e.mode?"":"sun"}function Ut(e){const{model:t,lang:i}=e,s=Qe(i,"mode",t.mode);return t.shadow?`${s} · ${Je(i,"shadow")}`:s}const Tt={day_score:"metric_day_score",solar_use:"metric_solar_use",objectives_met:"metric_objectives_met",no_grid:"metric_no_grid"},Ft=[["solar_use","sun"],["objectives_met","blue"],["no_grid","ok"]];function Rt(e){return e.metric||"day_score"}function Bt(e,t){const{model:i,lang:s}=e,o=i.metrics[t].value,r="7d"===i.period?`${Je(s,Tt[t])} · ${Je(s,"period_7d")}`:Je(s,Tt[t]);return null===o?Y`<div class="big none">—</div>
      <div class="caption">${Je(s,"no_data_yet")}</div>`:Y`<div class="big">${et(s,Math.round(o))}<small>%</small></div>
    <div class="caption">${r}</div>`}function Ht(e,t){const{model:i,lang:s}=e,{today:o,average:r}=i.metrics[t];if("7d"===i.period)return null===o?Q:Y`<div class="compare">${Je(s,"today_value",{value:it(s,o)})}</div>`;if(null===o||null===r)return Q;const n=Math.round(o-r);return 0===n?Y`<div class="compare">${Je(s,"same_as_average")}</div>`:Y`<div class="compare ${n>0?"up":"down"}">
    ${Je(s,1===Math.abs(n)?"vs_average_one":"vs_average",{arrow:n>0?"▲":"▼",points:et(s,Math.abs(n))})}
  </div>`}const Lt="M43.43 156.57 A80 80 0 1 1 156.57 156.57";function qt(e,t){return e.pulsing.has(t.id)?"pulse":""}function Wt(e,t){const{lang:i}=e,s=t.objective;if(!s)return"waiting_request"===t.reason?Y`<div class="goal muted">${Je(i,"objective_none_request")}</div>`:null!==t.solar&&t.solar>0?Y`<div class="goal muted">${et(i,t.solar,1)} kWh</div>`:Y`<div class="goal muted">—</div>`;const o=null!==s.value&&s.value>=99.95;let r;r="hours"===s.type?null===s.done||null===s.minimum?it(i,s.value):Je(i,"objective_hours",{done:et(i,Math.min(s.done,99),1),minimum:et(i,s.minimum,s.minimum%1?1:0)}):null===s.value?"request"===s.type?Je(i,"objective_none_request"):"—":Je(i,"urgency"===s.type?"objective_urgency":"objective_request",{value:it(i,s.value)});const n=s.blocked?Y`<em class="bad">${Je(i,"objective_blocked")}</em>`:s.final?Y`<em>${Je(i,"objective_final")}</em>`:Q;return Y`<div class="goal ${o?"met":null===s.value?"muted":""}">${r}${n}</div>`}function Dt(e){return null===e.priority?"·":String(e.priority)}function It(e,t){return Ue(t).map(t=>function(e,t){const{model:i,lang:s}=e,o=Je(s,"7d"===i.period?"period_7d":"period_today"),r=Je(s,`figure_${t}`),n=e=>et(s,e,null!==e&&e>=100?0:2);switch(t){case"savings":return i.savings.available?{key:t,name:r,value:et(s,i.savings.value,2),unit:i.currency,detail:o,tone:"ok",entity:i.savings.entity}:null;case"avoidable_spill":return i.avoidableSpill.available?{key:t,name:r,value:n(i.avoidableSpill.value),unit:"kWh",detail:null===i.spillTotal?o:Je(s,"detail_of_exported",{energy:et(s,i.spillTotal,1)}),tone:"sun",entity:i.avoidableSpill.entity}:null;case"grid_with_sun":return i.gridWithSun.available?{key:t,name:r,value:n(i.gridWithSun.value),unit:"kWh",detail:Je(s,"detail_managed_loads"),tone:"grid",entity:i.gridWithSun.entity}:null;case"budget":return i.budgetEntity?{key:t,name:r,value:et(s,null===i.budget?null:Math.round(i.budget)),unit:"W",detail:null===i.assigned?Je(s,"detail_now"):Je(s,"detail_assigned",{power:tt(s,i.assigned)}),tone:"",entity:i.budgetEntity}:null;case"solar_used":return i.solarUsed.available?{key:t,name:r,value:n(i.solarUsed.value),unit:"kWh",detail:null===i.production.value?o:Je(s,"detail_of_produced",{energy:et(s,i.production.value,1)}),tone:"",entity:i.solarUsed.entity}:null;case"production":return i.production.available?{key:t,name:r,value:n(i.production.value),unit:"kWh",detail:o,tone:"",entity:i.production.entity}:null;default:return null}}(e,t)).filter(e=>null!==e)}function Vt(e,t){const{line:i,lang:s}=e;return i?Y`<div class="timeline timeline-${t}">
    <div class="cap"><span>${Je(s,"timeline_title")}</span></div>
    ${"curve"===t?St(e,i,"timeline","small"):function(e,t,i){const s=t.buckets.length,o=null===t.now?100:bt(t,t.now);return kt(e,t,i,"strip",Y`<div class="strip-bar" aria-hidden="true">
      ${at(t).map(i=>{if(!i.kinds.length)return Q;const r=i.first/s*100,n=Math.min((i.first+i.count)/s*100,Math.max(o,r+.4))-r,a=100/i.kinds.length;return i.kinds.map((i,s)=>{const o=0===i.indexOf("load:")?i.slice(5):null,l=o?vt(e,o):"avoidable"===i?"hatch":"gridc";return Y`<i
            class=${l}
            data-run=${o?yt(e,t,o):i}
            style="left:${r.toFixed(2)}%;width:${n.toFixed(2)}%;top:${(a*s).toFixed(2)}%;height:${a.toFixed(2)}%"
          ></i>`})})}
    </div>`)}(e,i,"timeline")}
    ${At(e,i,"curve"===t)}
  </div>`:Q}const Gt=new Set(["on_delay","min_off_time","settling","waiting_higher","no_budget","source_change","fits"]);function Xt(e){return e.charAt(0).toLowerCase()+e.slice(1)}const Zt={header:{full:e=>{const{model:t,lang:i}=e,s=null===t.assigned&&null===t.free?"":null===t.free?Je(i,"header_assigned",{assigned:tt(i,t.assigned)}):Je(i,"header_line",{budget:tt(i,t.free),assigned:tt(i,t.assigned)});return Y`<div class="header full">
    <div class="mark">${Mt}</div>
    ${Et(e,t.budgetEntity,"head",e.title,Y`<div class="title ellipsis">${e.title}</div>
        ${s?Y`<div class="sub ellipsis">${s}</div>`:Q}`)}
    ${Et(e,t.modeEntity,`pill ${Nt(t)}`,Ut(e),Y`${Ut(e)}`)}
  </div>`},minimal:e=>Y`<div class="header minimal">
    <div class="title ellipsis">${e.title}</div>
    ${Et(e,e.model.modeEntity,"status",Ut(e),Y`<span class="dot ${Nt(e.model)}"></span><span>${Ut(e)}</span>`)}
  </div>`},hero:{rings:(e,t)=>{const{model:i,lang:s}=e,o=Rt(t),r=[88,72,56];return Y`<div class="hero hero-rings" data-metric=${o}>
    ${Et(e,i.metrics[o].entity,"dial",Je(s,Tt[o]),Y`<svg viewBox="0 0 200 200" aria-hidden="true">
          ${Ft.map(([e,t],s)=>function(e,t,i){const s=2*Math.PI*e,o=null===t?0:De(t,0,100)/100;return K`<circle class="ring-track" cx="100" cy="100" r=${e} stroke-width="11"></circle>
    ${o>.004?K`<circle
            class="ring ${i}"
            cx="100"
            cy="100"
            r=${e}
            stroke-width="11"
            stroke-dasharray="${(s*o).toFixed(1)} ${s.toFixed(1)}"
            transform="rotate(-90 100 100)"
          ></circle>`:Q}`}(r[s],i.metrics[e].value,t))}
        </svg>
        <div class="centre">${Bt(e,o)}</div>`)}
    <div class="legend">
      ${Ft.map(([t,r])=>Et(e,i.metrics[t].entity,"item "+(t===o?"chosen":""),Je(s,Tt[t]),Y`<span class="dot ${"blue"===r?"c1":r}"></span>
            <span class="name ellipsis">${Je(s,Tt[t])}</span>
            <span class="value" data-value=${t}>${it(s,i.metrics[t].value)}</span>`))}
    </div>
  </div>`},gauge:(e,t)=>{const{model:i,lang:s}=e,o=Rt(t),{value:r}=i.metrics[o],n=Ht(e,o),a=null===r?0:De(r,0,100);return Y`<div class="hero hero-gauge" data-metric=${o}>
    ${Et(e,i.metrics[o].entity,"gauge",Je(s,Tt[o]),Y`<svg viewBox="0 0 200 172" aria-hidden="true">
          <defs>
            <linearGradient id="ss-gauge" gradientUnits="userSpaceOnUse" x1="24" y1="0" x2="176" y2="0">
              <stop offset="0" stop-color="#006FFF"></stop>
              <stop offset="0.55" stop-color="#3D8BFF"></stop>
              <stop offset="1" stop-color="#FFB547"></stop>
            </linearGradient>
          </defs>
          <path class="ring-track" d=${Lt} stroke-width="14" stroke-linecap="round"></path>
          ${a>.4?K`<path
                class="gauge-value"
                d=${Lt}
                stroke="url(#ss-gauge)"
                stroke-width="14"
                pathLength="100"
                stroke-dasharray="${a.toFixed(1)} 100"
              ></path>`:Q}
        </svg>
        <div class="centre">${Bt(e,o)}</div>`)}
    ${n}
    <div class="trio">
      ${Ft.map(([t,o])=>Et(e,i.metrics[t].entity,"cell",Je(s,Tt[t]),Y`<div class="v" data-value=${t}>${it(s,i.metrics[t].value)}</div>
            <div class="k ellipsis">
              <i class=${"blue"===o?"c1":`dot ${o}`}></i>${Je(s,"objectives_met"===t?"metric_objectives_short":"solar_use"===t?"metric_solar_use_short":Tt[t])}
            </div>`))}
    </div>
  </div>`},curve:(e,t)=>{const{model:i,lang:s,line:o}=e,r=Rt(t);return Y`<div class="hero hero-curve" data-metric=${r}>
    <div class="top">
      ${Et(e,i.metrics[r].entity,"figure-block",Je(s,Tt[r]),Y`${Bt(e,r)}`)}
      ${function(e){const{model:t,lang:i}=e;if(null===t.grid)return Q;const s=t.grid<0;return Et(e,t.budgetEntity,"gridnow "+(s?"":"in"),Je(i,s?"grid_to_now":"grid_from_now",{power:tt(i,Math.abs(t.grid))}),Y`<span data-value="grid_now"
      >${Je(i,s?"grid_to_now":"grid_from_now",{power:tt(i,Math.abs(t.grid))})}</span
    >`)}(e)}
    </div>
    ${o?Y`${St(e,o,"hero","")} ${At(e,o,!0)}`:Q}
  </div>`},number:(e,t)=>{const{model:i,lang:s}=e,o=Rt(t);return Y`<div class="hero hero-number" data-metric=${o}>
    ${Et(e,i.metrics[o].entity,"figure-block",Je(s,Tt[o]),Y`${Bt(e,o)}`)}
    ${Ht(e,o)}
  </div>`}},split_now:{bar:e=>{const{model:t,lang:i}=e,s=t.loads.filter(e=>e.running),o=t.free||0,r=s.map(t=>({name:t.name,power:t.power||0,tone:t.tone,entity:t.entity,pulse:qt(e,t)}));o>0&&r.push({name:Je(i,"split_free"),power:o,tone:"cfree",entity:t.budgetEntity,pulse:""});const n=r.reduce((e,t)=>e+t.power,0);return Y`<div class="split split-bar">
    <div class="cap">
      <span>${Je(i,"split_title")}</span>
      <b data-value="split_total">${null!==t.budget||s.length?tt(i,n):"—"}</b>
    </div>
    <div class="bar">
      ${r.map(e=>Y`<i class=${e.tone} style="flex-grow:${Math.max(Math.round(e.power),1)}"></i>`)}
    </div>
    ${r.length?Y`<div class="keys">
          ${r.map(t=>Et(e,t.entity,`key ${t.pulse}`,`${t.name} ${tt(i,t.power)}`,Y`<span class="dot ${t.tone}"></span>
                <span class="ellipsis">${t.name}</span>
                <span class="w">${tt(i,t.power)}</span>`))}
        </div>`:Y`<div class="empty" style="margin-top:8px">${Je(i,"split_none")}</div>`}
  </div>`},flow:e=>{const{model:t,lang:i}=e,s=t.loads.filter(e=>e.running),o=t.free||0,r=s.reduce((e,t)=>e+(t.power||0),0)+o,n=null!==t.budget||s.length>0,a=Y`<span class="arrow" aria-hidden="true">${Ot}</span>`;return Y`<div class="split split-flow">
    <div class="flow">
      <div class="node source">
        ${zt}
        <span class="ellipsis">${Je(i,"flow_sun")}</span>
        <b data-value="split_total">${n?tt(i,r):"—"}</b>
      </div>
      ${s.map((t,s)=>Y`<span class="hop"
            >${0===s?a:Q}${Et(e,t.entity,`node chip ${qt(e,t)}`,`${t.name} ${tt(i,t.power)}`,Y`<span class="dot ${t.tone}"></span>
                <span class="ellipsis">${t.name}</span>
                <b>${tt(i,t.power)}</b>`)}</span
          >`)}
      ${o>0?Y`<span class="hop"
            >${a}${Et(e,t.budgetEntity,"node chip left",`${Je(i,"split_free")} ${tt(i,o)}`,Y`<span class="dot cfree"></span>
                <span class="ellipsis">${Je(i,"split_free")}</span>
                <b>${tt(i,o)}</b>`)}</span
          >`:Q}
    </div>
    ${s.length||o>0?Q:Y`<div class="empty">${Je(i,"split_none")}</div>`}
  </div>`}},loads:{bars:(e,t)=>{const i=pt(e.model,t.loads);return i.length?Y`<div class="loads loads-bars rows">
    ${i.map(t=>{const i=t.objective,s=i&&null!==i.value?De(i.value,0,100):null;return Et(e,t.entity,`load ${qt(e,t)}`,t.name,Y`<span class="prio" title=${Je(e.lang,"priority",{priority:Dt(t)})}
            >${Dt(t)}</span
          >
          <div class="name ellipsis" data-load=${t.name}>
            ${t.name}<small class="ellipsis">${function(e,t){const{lang:i}=e,s=Qe(i,"state",t.state);return t.running?`${s} · ${tt(i,t.power)}`:s}(e,t)}</small>
          </div>
          ${Wt(e,t)}
          ${i?Y`<div class="track">
                <i class=${null!==s&&s>=99.95?"met":""} style="width:${s||0}%"></i>
              </div>`:Q}`)})}
  </div>`:Q},priorities:(e,t)=>{const i=pt(e.model,t.loads,!0);if(!i.length)return Q;const{lang:s}=e;return Y`<div class="loads loads-priorities prows">
    ${i.map(t=>{const i=function(e){return e.running?{tone:"ok live",key:"dot_running"}:"waiting"===e.state?{tone:"sun",key:"dot_waiting"}:"blocked"===e.state&&"waiting_request"===e.reason?{tone:"idle",key:"dot_idle"}:"blocked"===e.state&&"target_reached"!==e.reason?{tone:"bad",key:"dot_blocked"}:{tone:"",key:"dot_off"}}(t);return Et(e,t.entity,`prow ${qt(e,t)}`,t.name,Y`<span class="n">${Dt(t)}</span>
          <span class="dot ${i.tone}" title=${Je(s,i.key)} data-dot=${i.key}></span>
          <div class="name ellipsis" data-load=${t.name}>
            ${t.name}<small class="ellipsis">${Qe(s,"reason",t.reason)}</small>
          </div>
          <span class="w">${t.running?tt(s,t.power):""}</span>
          ${Wt(e,t)}`)})}
  </div>`},rings:(e,t)=>{const i=pt(e.model,t.loads).filter(e=>null!==e.objective);if(!i.length)return Q;const{lang:s}=e,o=2*Math.PI*26;return Y`<div class="loads loads-rings">
    ${i.map(t=>{const i=t.objective,r=null===i.value?0:De(i.value,0,100)/100,n=i.blocked?"bad":r>=.9995?"ok":"blue";return Et(e,t.entity,`lring ${qt(e,t)}`,t.name,Y`<div class="lring-dial">
            <svg viewBox="0 0 64 64" aria-hidden="true">
              <circle class="ring-track" cx="32" cy="32" r=${26} stroke-width="6"></circle>
              ${r>.004?K`<circle
                    class="ring ${n}"
                    cx="32"
                    cy="32"
                    r=${26}
                    stroke-width="6"
                    stroke-dasharray="${(o*r).toFixed(1)} ${o.toFixed(1)}"
                    transform="rotate(-90 32 32)"
                  ></circle>`:Q}
            </svg>
            <span class="pct" data-ring=${t.name}
              >${null===i.value?"—":et(s,Math.round(i.value))}</span
            >
          </div>
          <div class="name ellipsis" data-load=${t.name}>${t.name}</div>
          ${Wt(e,t)}`)})}
  </div>`}},figures:{tiles:(e,t)=>{const i=It(e,t);return i.length?Y`<div class="figures figures-tiles tiles">
    ${i.map(t=>Et(e,t.entity,"tile",t.name,Y`<div class="k ellipsis">${t.name}</div>
          <div class="v ${t.tone}" data-figure=${t.key}>${t.value}<small>${t.unit}</small></div>
          <div class="d ellipsis">${t.detail}</div>`))}
  </div>`:Q},row:(e,t)=>{const i=It(e,t).slice(0,3);return i.length?Y`<div
    class="figures figures-row figrow"
    style="grid-template-columns:repeat(${i.length},minmax(0,1fr))"
  >
    ${i.map(t=>Et(e,t.entity,"cell",t.name,Y`<div class="k ellipsis">${t.name}</div>
          <div class="v ${t.tone}" data-figure=${t.key}>${t.value}<small>${t.unit}</small></div>`))}
  </div>`:Q},inline:(e,t)=>{const i=It(e,t).slice(0,3);return i.length?Y`<div
    class="figures figures-inline figinline"
    style="grid-template-columns:repeat(${i.length},minmax(0,1fr))"
  >
    ${i.map(t=>Et(e,t.entity,"cell",t.name,Y`<div class="v ${t.tone}" data-figure=${t.key}>${t.value}<small>${t.unit}</small></div>
          <div class="k ellipsis">${t.name}</div>`))}
  </div>`:Q}},timeline:{strip:e=>Vt(e,"strip"),curve:e=>Vt(e,"curve")},footer:{sentence:e=>Y`<div class="footer footer-sentence">
    ${jt}
    <div data-sentence>${function(e){const{model:t,lang:i}=e;if(null===t.mode)return Je(i,"footer_unknown");if("paused"===t.mode)return Je(i,"footer_paused");if("zero_injection"===t.mode)return Je(i,"footer_zero_injection");const s=[],o=e=>Xt(Qe(i,"reason",e.reason));if("no_solar"===t.mode){const e=t.loads.find(e=>e.running&&0===(e.reason||"").indexOf("grid_fill"));s.push(e?Je(i,"footer_no_solar_fill",{load:e.name}):Je(i,"footer_no_solar"))}else{const e=t.loads.filter(e=>e.running);e.length?s.push(Je(i,"footer_sharing",{power:tt(i,e.reduce((e,t)=>e+(t.power||0),0)),loads:e.map(e=>Je(i,"load_power",{load:e.name,power:tt(i,e.power)})).join(", ")})):null!==t.free&&t.free>0?s.push(Je(i,"footer_free",{power:tt(i,t.free)})):s.push(Je(i,"footer_no_surplus"));const r=t.loads.find(e=>"blocked"===e.state&&"switched_off"===e.reason),n=t.loads.find(e=>e.managed&&!e.running&&Gt.has(e.reason||"")),a=t.loads.filter(e=>e.objective&&e.objective.counted);r?s.push(Je(i,"footer_blocked",{load:r.name,reason:o(r)})):n?s.push(Je(i,"footer_waits",{load:n.name,reason:o(n)})):a.length&&a.every(e=>null!==e.objective.value&&e.objective.value>=99.95)&&s.push(Je(i,"footer_all_met"))}const r=t.last;return r&&null!==r.time&&r.load&&e.now-r.time<6e5&&s.push(Je(i,"footer_last",{ago:ot(i,r.time,e.now),load:r.load,action:Xt(Qe(i,"action",r.action))})),t.shadow&&s.push(Je(i,"footer_shadow")),s.join(" ")}(e)}</div>
  </div>`,last_decision:e=>{const{model:t,lang:i}=e,s=t.last,o=s?Y`<b
          >${Je(i,"last_line",{action:Qe(i,"action",s.action),load:s.load||"—"})}</b
        >${null!==s.time?Y` · ${ot(i,s.time,e.now)}`:Q}${s.shadow?Y` · ${Je(i,"simulated")}`:Q}
        ${s.reason?Y`<div>${Qe(i,"reason",s.reason)}</div>`:Q}`:Y`${Je(i,"last_none")}`;return Et(e,t.lastEntity,"footer footer-last",Je(i,"last_decision"),Y`${Pt}
      <div data-last>
        <div>${Je(i,"last_decision")}</div>
        ${o}
      </div>`)}}};const Yt=p`
  :host {
    display: block;
    container-type: inline-size;
    --ss-bg: linear-gradient(
      155deg,
      rgba(15, 26, 52, 0.8) 0%,
      rgba(8, 14, 32, 0.76) 58%,
      rgba(9, 22, 44, 0.8) 100%
    );
    --ss-border: rgba(61, 139, 255, 0.26);
    --ss-shadow:
      0 0 0 1px rgba(61, 139, 255, 0.05), 0 10px 40px rgba(0, 0, 0, 0.35),
      0 0 34px rgba(0, 111, 255, 0.1), inset 0 1px 0 rgba(255, 255, 255, 0.07);
    --ss-blur: blur(18px) saturate(140%);
    --ss-radius: 22px;
    --ss-text: #eef3ff;
    --ss-muted: rgba(222, 232, 255, 0.64);
    --ss-faint: rgba(222, 232, 255, 0.13);
    --ss-panel: rgba(255, 255, 255, 0.045);
    --ss-panel-border: rgba(255, 255, 255, 0.07);
    --ss-track: rgba(255, 255, 255, 0.09);
    /* Brand colours: blue for the loads, amber for the sun, teal for what is
       met or taken without grid, purple for the grid. */
    --ss-blue: #006fff;
    --ss-blue-2: #3d8bff;
    --ss-blue-3: #7fb2ff;
    --ss-blue-4: #b4d2ff;
    --ss-blue-text: #7fb2ff;
    --ss-sun: #ffb547;
    --ss-ok: #2dd4bf;
    --ss-grid: #a78bfa;
    --ss-bad: #fb7185;
    --ss-blue-soft: rgba(0, 111, 255, 0.18);
    --ss-sun-soft: rgba(255, 181, 71, 0.15);
    --ss-ok-soft: rgba(45, 212, 191, 0.14);
    --ss-grid-soft: rgba(167, 139, 250, 0.16);
    --ss-bad-soft: rgba(251, 113, 133, 0.14);
    --ss-grey-soft: rgba(222, 232, 255, 0.09);
    --ss-tip: #0d1730;
    --ss-font: var(
      --paper-font-body1_-_font-family,
      var(--ha-font-family-body, Inter, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif)
    );
    /* The figures use Space Grotesk only when the dashboard already has it. */
    --ss-figures: "Space Grotesk", var(--ss-font);
  }
  :host([theme="auto"]) {
    --ss-bg: var(--ha-card-background, var(--card-background-color, #fff));
    --ss-border: var(--ha-card-border-color, var(--divider-color, #e0e0e0));
    --ss-shadow: var(--ha-card-box-shadow, none);
    --ss-blur: none;
    --ss-radius: var(--ha-card-border-radius, 12px);
    --ss-text: var(--primary-text-color, #1c1c1c);
    --ss-muted: var(--secondary-text-color, #6b7280);
    --ss-faint: var(--divider-color, rgba(0, 0, 0, 0.12));
    --ss-panel: rgba(127, 127, 127, 0.08);
    --ss-panel-border: rgba(127, 127, 127, 0.14);
    --ss-track: rgba(127, 127, 127, 0.2);
    --ss-blue-text: #005fdb;
    --ss-sun: #e08c00;
    --ss-ok: #0f9f8f;
    --ss-grid: #7c5cd6;
    --ss-bad: #d9415d;
    --ss-blue-soft: rgba(0, 111, 255, 0.12);
    --ss-sun-soft: rgba(224, 140, 0, 0.14);
    --ss-ok-soft: rgba(15, 159, 143, 0.13);
    --ss-grid-soft: rgba(124, 92, 214, 0.13);
    --ss-bad-soft: rgba(217, 65, 93, 0.12);
    --ss-grey-soft: rgba(127, 127, 127, 0.12);
    --ss-tip: var(--ha-card-background, var(--card-background-color, #fff));
  }
  /* The Home Assistant theme is dark: the bright tones read well as text. */
  :host([theme="auto"][dark]) {
    --ss-blue-text: #7fb2ff;
    --ss-sun: #ffb547;
    --ss-ok: #2dd4bf;
    --ss-grid: #a78bfa;
    --ss-bad: #fb7185;
  }
  /* Without the blur behind the card, the glass needs to be more opaque. */
  @supports not ((backdrop-filter: blur(1px)) or (-webkit-backdrop-filter: blur(1px))) {
    :host(:not([theme="auto"])) {
      --ss-bg: linear-gradient(155deg, #101b36 0%, #0a1124 58%, #0b182f 100%);
    }
  }
  ha-card {
    display: block;
    position: relative;
    overflow: hidden;
    box-sizing: border-box;
    height: 100%;
    padding: 18px;
    color: var(--ss-text);
    background: var(--ss-bg);
    border: 1px solid var(--ss-border);
    border-radius: var(--ss-radius);
    box-shadow: var(--ss-shadow);
    -webkit-backdrop-filter: var(--ss-blur);
    backdrop-filter: var(--ss-blur);
    font-family: var(--ss-font);
    font-size: 14px;
    line-height: 1.35;
    -webkit-font-smoothing: antialiased;
  }
  [role="button"] {
    cursor: pointer;
    border-radius: 10px;
    -webkit-tap-highlight-color: transparent;
  }
  [role="button"]:focus {
    outline: none;
  }
  [role="button"]:focus-visible {
    outline: 2px solid var(--ss-blue-2);
    outline-offset: 2px;
  }
  .message {
    padding: 28px 12px;
    text-align: center;
    color: var(--ss-muted);
  }
  .message b {
    display: block;
    color: var(--ss-text);
    margin-bottom: 4px;
  }
  .message code {
    display: block;
    margin-top: 8px;
    font-size: 12px;
    white-space: pre-wrap;
    word-break: break-word;
    color: var(--ss-bad);
  }
  .sections {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 16px;
  }
  .figure {
    font-family: var(--ss-figures);
    font-variant-numeric: tabular-nums;
    letter-spacing: -0.01em;
  }
  .ellipsis {
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  /* Header */
  .header {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr) auto;
    align-items: center;
    gap: 12px;
  }
  .mark {
    width: 38px;
    height: 38px;
    border-radius: 12px;
    display: grid;
    place-items: center;
    color: var(--ss-sun);
    background: var(--ss-blue-soft);
  }
  .mark svg {
    width: 22px;
    height: 22px;
  }
  .title {
    font-size: 18px;
    font-weight: 650;
    letter-spacing: 0.01em;
  }
  .sub {
    margin-top: 1px;
    font-size: 12.5px;
    color: var(--ss-muted);
  }
  .header.minimal {
    grid-template-columns: minmax(0, 1fr) auto;
  }
  .header.minimal .title {
    font-size: 15px;
  }
  .pill {
    display: inline-block;
    padding: 5px 11px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 650;
    line-height: 1.2;
    white-space: nowrap;
    color: var(--ss-muted);
    background: var(--ss-grey-soft);
  }
  .pill.ok {
    color: var(--ss-ok);
    background: var(--ss-ok-soft);
  }
  .pill.sun {
    color: var(--ss-sun);
    background: var(--ss-sun-soft);
  }
  .pill.grid {
    color: var(--ss-grid);
    background: var(--ss-grid-soft);
  }
  .status {
    display: grid;
    grid-template-columns: auto auto;
    align-items: center;
    gap: 7px;
    font-size: 12.5px;
    color: var(--ss-muted);
  }
  .dot {
    display: block;
    width: 9px;
    height: 9px;
    border-radius: 50%;
    background: var(--ss-muted);
  }
  .dot.ok {
    background: var(--ss-ok);
  }
  .dot.sun {
    background: var(--ss-sun);
  }
  .dot.bad {
    background: var(--ss-bad);
  }
  .dot.grid {
    background: var(--ss-grid);
  }
  .dot.idle {
    background: none;
    box-shadow: inset 0 0 0 2px var(--ss-muted);
    opacity: 0.7;
  }
  .dot.live {
    animation: ss-pulse 2.4s ease-in-out infinite;
  }
  @keyframes ss-pulse {
    0%,
    100% {
      box-shadow: 0 0 0 0 rgba(45, 212, 191, 0.5);
    }
    50% {
      box-shadow: 0 0 0 5px rgba(45, 212, 191, 0);
    }
  }

  /* Hero */
  .big {
    font-family: var(--ss-figures);
    font-variant-numeric: tabular-nums;
    font-size: 46px;
    font-weight: 600;
    line-height: 1;
    letter-spacing: -0.03em;
  }
  .big small {
    font-size: 0.42em;
    font-weight: 500;
    letter-spacing: 0;
    margin-left: 2px;
    color: var(--ss-muted);
  }
  .big.none {
    font-size: 34px;
    color: var(--ss-muted);
  }
  .caption {
    margin-top: 5px;
    font-size: 12.5px;
    color: var(--ss-muted);
  }
  .hero-rings {
    display: grid;
    grid-template-columns: minmax(0, 190px) minmax(0, 1fr);
    gap: 18px;
    align-items: center;
  }
  .dial {
    position: relative;
  }
  .dial svg {
    display: block;
    width: 100%;
    height: auto;
  }
  .dial .centre {
    position: absolute;
    left: 14%;
    right: 14%;
    top: 50%;
    transform: translateY(-50%);
    text-align: center;
  }
  .dial .big {
    font-size: 40px;
  }
  .dial .big.none {
    font-size: 28px;
  }
  .dial .caption {
    font-size: 11.5px;
    line-height: 1.2;
  }
  .ring-track {
    fill: none;
    stroke: var(--ss-track);
  }
  .ring {
    fill: none;
    stroke-linecap: round;
    transition: stroke-dasharray 0.9s cubic-bezier(0.2, 0.7, 0.2, 1);
  }
  .ring.sun {
    stroke: var(--ss-sun);
  }
  .ring.blue {
    stroke: var(--ss-blue-2);
  }
  .ring.ok {
    stroke: var(--ss-ok);
  }
  .legend {
    display: grid;
    gap: 4px;
  }
  .legend .item {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr) auto;
    align-items: center;
    gap: 10px;
    min-height: 36px;
    padding: 0 4px;
  }
  .legend .name {
    font-size: 13.5px;
    color: var(--ss-muted);
  }
  .legend .value {
    font-family: var(--ss-figures);
    font-variant-numeric: tabular-nums;
    font-size: 17px;
    font-weight: 600;
  }
  .legend .item.chosen .name {
    color: var(--ss-text);
  }
  .hero-gauge {
    text-align: center;
  }
  .gauge {
    position: relative;
    max-width: 250px;
    margin: 0 auto;
  }
  .gauge svg {
    display: block;
    width: 100%;
    height: auto;
  }
  .gauge .centre {
    position: absolute;
    left: 18%;
    right: 18%;
    top: 36%;
    text-align: center;
  }
  .gauge-value {
    fill: none;
    stroke-linecap: round;
    transition: stroke-dasharray 0.9s cubic-bezier(0.2, 0.7, 0.2, 1);
  }
  .compare {
    margin-top: -6px;
    font-size: 13px;
    color: var(--ss-muted);
  }
  .compare.up {
    color: var(--ss-ok);
  }
  .compare.down {
    color: var(--ss-sun);
  }
  .trio {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 8px;
    margin-top: 14px;
  }
  .trio .cell {
    padding: 6px 2px;
  }
  .trio .v {
    font-family: var(--ss-figures);
    font-variant-numeric: tabular-nums;
    font-size: 18px;
    font-weight: 600;
  }
  .trio .k {
    margin-top: 1px;
    font-size: 11.5px;
    color: var(--ss-muted);
  }
  .trio .k i {
    display: inline-block;
    width: 7px;
    height: 7px;
    margin-right: 5px;
    border-radius: 50%;
    vertical-align: 1px;
  }

  /* Surplus now */
  .cap {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    align-items: baseline;
    gap: 10px;
    margin-bottom: 8px;
    font-size: 12.5px;
    color: var(--ss-muted);
  }
  .cap b {
    font-family: var(--ss-figures);
    font-variant-numeric: tabular-nums;
    font-size: 14px;
    font-weight: 600;
    color: var(--ss-text);
  }
  .bar {
    display: flex;
    height: 14px;
    border-radius: 7px;
    overflow: hidden;
    background: var(--ss-track);
  }
  .bar i {
    display: block;
    flex: 1 1 0;
    min-width: 3px;
    transition: flex-grow 0.7s cubic-bezier(0.2, 0.7, 0.2, 1);
  }
  .bar i + i {
    margin-left: 2px;
  }
  /* Margins, not a gap: old browsers only know it in grids. */
  .keys {
    display: flex;
    flex-wrap: wrap;
    margin-top: 4px;
  }
  .key {
    display: inline-grid;
    grid-template-columns: auto auto auto;
    align-items: center;
    gap: 7px;
    max-width: 100%;
    margin: 6px 18px 0 0;
    font-size: 13px;
  }
  .key .w {
    font-family: var(--ss-figures);
    font-variant-numeric: tabular-nums;
    color: var(--ss-muted);
  }
  .c0 {
    background: var(--ss-blue);
  }
  .c1 {
    background: var(--ss-blue-2);
  }
  .c2 {
    background: var(--ss-blue-3);
  }
  .c3 {
    background: var(--ss-blue-4);
  }
  .cfree {
    background: var(--ss-sun);
    opacity: 0.55;
  }
  .empty {
    font-size: 13px;
    color: var(--ss-muted);
  }

  /* Loads */
  .rows {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 12px;
  }
  .load {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr) auto;
    align-items: center;
    gap: 6px 10px;
  }
  .prio {
    width: 24px;
    height: 24px;
    border-radius: 8px;
    display: grid;
    place-items: center;
    font-family: var(--ss-figures);
    font-size: 13px;
    font-weight: 600;
    color: var(--ss-blue-text);
    background: var(--ss-blue-soft);
  }
  .load .name,
  .prow .name {
    font-size: 14px;
    font-weight: 600;
  }
  .load small,
  .prow small {
    display: block;
    font-size: 12px;
    font-weight: 400;
    color: var(--ss-muted);
  }
  .goal {
    font-family: var(--ss-figures);
    font-variant-numeric: tabular-nums;
    font-size: 13.5px;
    text-align: right;
    white-space: nowrap;
  }
  .goal.met {
    color: var(--ss-ok);
  }
  .goal.muted {
    color: var(--ss-muted);
  }
  .goal em {
    font-style: normal;
    font-size: 11.5px;
    color: var(--ss-muted);
    margin-left: 5px;
  }
  .goal em.bad {
    color: var(--ss-bad);
  }
  .track {
    grid-column: 1 / -1;
    height: 6px;
    border-radius: 3px;
    overflow: hidden;
    background: var(--ss-track);
  }
  .track i {
    display: block;
    height: 100%;
    border-radius: 3px;
    background: var(--ss-blue-2);
    transition: width 0.7s cubic-bezier(0.2, 0.7, 0.2, 1);
  }
  .track i.met {
    background: var(--ss-ok);
  }
  .prows {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
  }
  .prow {
    display: grid;
    grid-template-columns: 20px auto minmax(0, 1fr) auto auto;
    align-items: center;
    gap: 10px;
    min-height: 44px;
    padding: 4px 2px;
    border-top: 1px solid var(--ss-faint);
    border-radius: 0;
  }
  .prow:first-child {
    border-top: 0;
  }
  .prow .n {
    font-family: var(--ss-figures);
    font-size: 13px;
    font-weight: 600;
    text-align: center;
    color: var(--ss-muted);
  }
  .prow .w {
    font-family: var(--ss-figures);
    font-variant-numeric: tabular-nums;
    font-size: 13.5px;
    color: var(--ss-muted);
    white-space: nowrap;
  }

  /* Figures */
  .tiles {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 10px;
  }
  .tile {
    padding: 12px 14px;
    border-radius: 14px;
    background: var(--ss-panel);
    border: 1px solid var(--ss-panel-border);
  }
  .tile .k,
  .cell .k {
    font-size: 12px;
    color: var(--ss-muted);
  }
  .tile .v {
    margin-top: 4px;
    font-family: var(--ss-figures);
    font-variant-numeric: tabular-nums;
    font-size: 25px;
    font-weight: 600;
    line-height: 1.1;
    letter-spacing: -0.02em;
  }
  .tile .v small,
  .figrow .v small {
    font-size: 0.52em;
    font-weight: 500;
    letter-spacing: 0;
    margin-left: 4px;
    color: var(--ss-muted);
  }
  .tile .d {
    margin-top: 3px;
    font-size: 12px;
    color: var(--ss-muted);
  }
  .figrow {
    display: grid;
    gap: 8px;
  }
  .figrow .cell {
    padding: 10px 12px;
    border-radius: 12px;
    background: var(--ss-panel);
    border: 1px solid var(--ss-panel-border);
  }
  .figrow .v {
    margin-top: 3px;
    font-family: var(--ss-figures);
    font-variant-numeric: tabular-nums;
    font-size: 19px;
    font-weight: 600;
    letter-spacing: -0.02em;
  }
  .v.ok {
    color: var(--ss-ok);
  }
  .v.sun {
    color: var(--ss-sun);
  }
  .v.grid {
    color: var(--ss-grid);
  }

  /* Footer */
  .footer {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr);
    gap: 10px;
    padding-top: 13px;
    border-top: 1px solid var(--ss-faint);
    font-size: 13px;
    line-height: 1.45;
    color: var(--ss-muted);
    border-radius: 0;
  }
  .footer svg {
    width: 16px;
    height: 16px;
    margin-top: 2px;
    color: var(--ss-blue-text);
  }
  .footer b {
    font-weight: 600;
    color: var(--ss-text);
  }

  /* Hero: curve and number */
  .hero-curve .top {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    align-items: start;
    gap: 12px;
    margin-bottom: 10px;
  }
  .gridnow {
    padding: 5px 11px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 650;
    line-height: 1.2;
    white-space: nowrap;
    color: var(--ss-muted);
    background: var(--ss-grey-soft);
  }
  .gridnow.in {
    color: var(--ss-grid);
    background: var(--ss-grid-soft);
  }
  .hero-number {
    padding: 8px 0 4px;
    text-align: center;
  }
  .hero-number .big {
    font-size: 68px;
  }
  .hero-number .big.none {
    font-size: 40px;
  }
  .hero-number .compare {
    margin-top: 8px;
  }

  /* The line of the day: curve and strip */
  .plot {
    position: relative;
    border-radius: 8px;
    cursor: crosshair;
    touch-action: pan-y;
    -webkit-tap-highlight-color: transparent;
  }
  .plot:focus {
    outline: none;
  }
  .plot:focus-visible {
    outline: 2px solid var(--ss-blue-2);
    outline-offset: 3px;
  }
  .plot.curve {
    height: 150px;
  }
  .plot.curve.small {
    height: 92px;
  }
  .plot svg {
    display: block;
    width: 100%;
    height: 100%;
    animation: ss-reveal 1.3s cubic-bezier(0.3, 0.6, 0.3, 1) both;
  }
  @keyframes ss-reveal {
    from {
      -webkit-clip-path: inset(0 100% 0 0);
      clip-path: inset(0 100% 0 0);
    }
    to {
      -webkit-clip-path: inset(0 0 0 0);
      clip-path: inset(0 0 0 0);
    }
  }
  .area {
    stroke: none;
    opacity: 0.92;
  }
  .area.c0 {
    fill: var(--ss-blue);
  }
  .area.c1 {
    fill: var(--ss-blue-2);
  }
  .area.c2 {
    fill: var(--ss-blue-3);
  }
  .area.c3 {
    fill: var(--ss-blue-4);
  }
  .area.spill {
    fill: var(--ss-sun);
    opacity: 0.14;
  }
  .area.avoid {
    fill: var(--ss-sun);
    opacity: 0.2;
  }
  .hatch-ink {
    fill: var(--ss-sun);
  }
  .area.gridc {
    fill: var(--ss-grid);
    opacity: 0.8;
  }
  .axis {
    fill: none;
    stroke: var(--ss-muted);
    stroke-width: 1;
    opacity: 0.45;
    vector-effect: non-scaling-stroke;
  }
  .surplus {
    fill: none;
    stroke: var(--ss-sun);
    stroke-width: 2;
    stroke-linejoin: round;
    stroke-linecap: round;
    vector-effect: non-scaling-stroke;
  }
  .plot.strip {
    height: 26px;
    margin-top: 16px;
  }
  .strip-bar {
    position: absolute;
    left: 0;
    right: 0;
    top: 4px;
    bottom: 4px;
    border-radius: 7px;
    overflow: hidden;
    background: var(--ss-track);
  }
  .strip-bar i {
    display: block;
    position: absolute;
  }
  .hatch {
    background: repeating-linear-gradient(
      135deg,
      var(--ss-sun) 0,
      var(--ss-sun) 2px,
      var(--ss-sun-soft) 2px,
      var(--ss-sun-soft) 5px
    );
  }
  .gridc {
    background: var(--ss-grid);
  }
  .spill {
    background: var(--ss-sun);
    opacity: 0.3;
  }
  .sunline {
    background: var(--ss-sun);
  }
  .now {
    position: absolute;
    top: 0;
    bottom: 0;
    width: 0;
    border-left: 1.5px dashed var(--ss-text);
    opacity: 0.85;
    pointer-events: none;
  }
  .now span {
    position: absolute;
    top: -1px;
    left: 5px;
    font-size: 10.5px;
    font-weight: 650;
    line-height: 1;
    white-space: nowrap;
  }
  .now.flip span {
    left: auto;
    right: 5px;
  }
  .plot.strip .now span {
    top: -14px;
    left: 0;
    transform: translateX(-50%);
  }
  .plot.strip .now.flip span {
    right: 0;
    transform: none;
  }
  .cursor {
    position: absolute;
    top: 0;
    bottom: 0;
    width: 0;
    border-left: 1px solid var(--ss-text);
    pointer-events: none;
  }
  .tip {
    position: absolute;
    top: 6px;
    z-index: 2;
    box-sizing: border-box;
    min-width: 168px;
    max-width: 230px;
    padding: 8px 10px;
    border-radius: 10px;
    font-size: 12px;
    line-height: 1.3;
    color: var(--ss-text);
    background: var(--ss-tip);
    border: 1px solid var(--ss-panel-border);
    box-shadow: 0 6px 22px rgba(0, 0, 0, 0.35);
    pointer-events: none;
    visibility: hidden;
    opacity: 0;
    transform: translateX(10px);
    transition: opacity 0.15s;
  }
  .tip.left {
    transform: translateX(-100%) translateX(-10px);
  }
  .tip.shown {
    visibility: visible;
    opacity: 1;
  }
  .plot.strip .tip {
    top: auto;
    bottom: 34px;
  }
  .tip b {
    font-family: var(--ss-figures);
    font-weight: 600;
  }
  .trow {
    display: grid;
    grid-template-columns: 8px minmax(0, 1fr) auto;
    align-items: center;
    gap: 7px;
    margin-top: 4px;
  }
  .trow i {
    display: block;
    width: 8px;
    height: 8px;
    border-radius: 2px;
  }
  .trow span {
    color: var(--ss-muted);
  }
  .trow .w {
    font-family: var(--ss-figures);
    font-variant-numeric: tabular-nums;
    color: var(--ss-text);
    white-space: nowrap;
  }
  .hours {
    position: relative;
    height: 15px;
    margin-top: 5px;
    font-size: 10.5px;
    color: var(--ss-muted);
  }
  .hours span {
    position: absolute;
    top: 0;
    white-space: nowrap;
    transform: translateX(-50%);
  }
  .hours span.first {
    transform: none;
  }
  .hours span.last {
    transform: translateX(-100%);
  }
  .chart-keys .key {
    grid-template-columns: auto auto;
    margin: 6px 14px 0 0;
    font-size: 12px;
    color: var(--ss-muted);
  }
  .dot.sq {
    border-radius: 3px;
  }
  .timeline .cap {
    margin-bottom: 4px;
  }

  /* Surplus now: flow */
  .flow {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    margin: -6px 0 0 -6px;
  }
  .node {
    display: inline-grid;
    grid-template-columns: auto minmax(0, 1fr) auto;
    align-items: center;
    gap: 7px;
    box-sizing: border-box;
    max-width: calc(100% - 6px);
    min-height: 36px;
    margin: 6px 0 0 6px;
    padding: 6px 12px;
    border-radius: 999px;
    font-size: 13px;
    background: var(--ss-panel);
    border: 1px solid var(--ss-panel-border);
  }
  .node b {
    font-family: var(--ss-figures);
    font-variant-numeric: tabular-nums;
    font-weight: 600;
    white-space: nowrap;
  }
  .node.source {
    color: var(--ss-text);
    background: var(--ss-sun-soft);
    border-color: transparent;
  }
  .node.source svg {
    display: block;
    width: 17px;
    height: 17px;
    color: var(--ss-sun);
  }
  .node.left {
    border-style: dashed;
  }
  /* The arrow goes with what it points at when the line wraps. */
  .hop {
    display: inline-flex;
    align-items: center;
    max-width: 100%;
  }
  .hop .node {
    flex: 0 1 auto;
    min-width: 0;
  }
  .arrow {
    display: block;
    flex: none;
    margin: 6px 0 0 6px;
    color: var(--ss-muted);
  }
  .arrow svg {
    display: block;
    width: 16px;
    height: 16px;
    animation: ss-nudge 1.8s ease-in-out infinite;
  }
  @keyframes ss-nudge {
    0%,
    100% {
      transform: translateX(-1px);
      opacity: 0.55;
    }
    50% {
      transform: translateX(2px);
      opacity: 1;
    }
  }
  .split-flow .empty {
    margin-top: 8px;
  }

  /* Loads: rings */
  .loads-rings {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(86px, 1fr));
    gap: 8px;
  }
  .lring {
    min-width: 0;
    padding: 6px 2px;
    text-align: center;
  }
  .lring-dial {
    position: relative;
    width: 64px;
    height: 64px;
    margin: 0 auto 6px;
  }
  .lring-dial svg {
    display: block;
    width: 100%;
    height: 100%;
  }
  .pct {
    position: absolute;
    left: 0;
    right: 0;
    top: 50%;
    transform: translateY(-50%);
    font-family: var(--ss-figures);
    font-variant-numeric: tabular-nums;
    font-size: 15px;
    font-weight: 600;
    line-height: 1;
  }
  .lring .name {
    font-size: 13px;
    font-weight: 600;
  }
  .lring .goal {
    margin-top: 1px;
    font-size: 12px;
    text-align: center;
    white-space: normal;
    color: var(--ss-muted);
  }
  .lring .goal.met {
    color: var(--ss-ok);
  }
  .lring .goal em {
    display: block;
    margin: 0;
  }
  .ring.bad {
    stroke: var(--ss-bad);
  }

  /* Figures: inline */
  .figinline {
    display: grid;
    text-align: center;
  }
  .figinline .cell {
    padding: 2px 6px;
    border-left: 1px solid var(--ss-faint);
    border-radius: 0;
  }
  .figinline .cell:first-child {
    border-left: 0;
  }
  .figinline .v {
    font-family: var(--ss-figures);
    font-variant-numeric: tabular-nums;
    font-size: 22px;
    font-weight: 600;
    letter-spacing: -0.02em;
  }
  .figinline .v small {
    font-size: 0.52em;
    font-weight: 500;
    letter-spacing: 0;
    margin-left: 4px;
    color: var(--ss-muted);
  }
  .figinline .k {
    margin-top: 2px;
  }

  /* Motion: the card comes in, the rings and the gauge are drawn, and a load
     that has just changed is marked for a moment. */
  .sections > * {
    animation: ss-in 0.55s cubic-bezier(0.2, 0.7, 0.2, 1) both;
  }
  .sections > *:nth-child(2) {
    animation-delay: 0.05s;
  }
  .sections > *:nth-child(3) {
    animation-delay: 0.1s;
  }
  .sections > *:nth-child(4) {
    animation-delay: 0.15s;
  }
  .sections > *:nth-child(5) {
    animation-delay: 0.2s;
  }
  .sections > *:nth-child(6) {
    animation-delay: 0.25s;
  }
  .sections > *:nth-child(7) {
    animation-delay: 0.3s;
  }
  @keyframes ss-in {
    from {
      opacity: 0;
      transform: translateY(8px);
    }
    to {
      opacity: 1;
      transform: none;
    }
  }
  .ring,
  .gauge-value {
    animation: ss-draw 1.1s cubic-bezier(0.2, 0.7, 0.2, 1) both;
  }
  @keyframes ss-draw {
    from {
      stroke-dasharray: 0 999;
    }
  }
  .pulse {
    animation: ss-flash 1.5s ease-out 2;
  }
  @keyframes ss-flash {
    0% {
      background-color: var(--ss-blue-soft);
      box-shadow: 0 0 0 0 rgba(61, 139, 255, 0.55);
    }
    100% {
      box-shadow: 0 0 0 9px rgba(61, 139, 255, 0);
    }
  }

  ${function(e,t,i){const s=i.map(([e,t])=>`${e}{${t}}`).join(""),o=i.map(([e,i])=>`${(e=>e.split(",").map(e=>`:host(.${t}) ${e.trim()}`).join(","))(e)}{${i}}`).join("");return u(`@container (${e}){${s}}${o}`)}("max-width: 380px","ss-narrow",[["ha-card","padding:14px"],[".hero-rings","grid-template-columns:minmax(0,1fr);gap:10px"],[".dial","max-width:180px;margin:0 auto"],[".legend","grid-template-columns:repeat(3,minmax(0,1fr))"],[".legend .item","grid-template-columns:minmax(0,1fr);gap:2px;justify-items:center;text-align:center;padding:4px 0"],[".legend .name","font-size:11.5px"],[".gauge","max-width:190px"],[".big","font-size:38px"],[".tiles","grid-template-columns:minmax(0,1fr)"],[".tile .v","font-size:22px"],[".figrow .cell","padding:8px 9px"],[".figrow .v","font-size:16px"],[".prow","gap:8px"],[".hero-curve .top","grid-template-columns:minmax(0,1fr)"],[".gridnow","justify-self:start"],[".plot.curve","height:128px"],[".hero-number .big","font-size:56px"],[".figinline .v","font-size:18px"],[".figinline .cell","padding:2px 3px"],[".tip","min-width:150px"]])}

  /* No motion: the option of the card, or the browser asks for less. */
  :host(.ss-still) * {
    animation: none !important;
    transition: none !important;
  }
  @media (prefers-reduced-motion: reduce) {
    * {
      animation: none !important;
      transition: none !important;
    }
  }
`,Kt="undefined"!=typeof CSS&&"function"==typeof CSS.supports&&CSS.supports("container-type","inline-size");class Jt extends _e{constructor(){super(...arguments),this.refreshMs=3e5,this._failed=!1,this._tick=0,this._probe=null,this._loading=!1,this._changed={},this._retryAt=0,this._setProbe=e=>{const t=this._probe;e!==t&&(e&&t&&e.key===t.key&&e.index===t.index||(this._probe=e))},this._open=e=>{e&&this.dispatchEvent(new CustomEvent("hass-more-info",{detail:{entityId:e},bubbles:!0,composed:!0}))}}static getConfigElement(){return document.createElement("solarsplit-card-editor")}static getStubConfig(){return{}}setConfig(e){if(!e||"object"!=typeof e)throw new Error("Invalid configuration");this._config={...e},this._resolved=Pe(this._config)}getCardSize(){return 8}getGridOptions(){return{columns:12,min_columns:6,rows:"auto",min_rows:3}}get _lang(){return Ke(this.hass,this._config?this._config.language:void 0)}connectedCallback(){super.connectedCallback(),Kt||!("ResizeObserver"in window)||this._sizer||(this._sizer=new ResizeObserver(e=>{const t=e[0].contentRect.width;t&&this.classList.toggle("ss-narrow",t<=380)}),this._sizer.observe(this)),this._refresh=window.setInterval(()=>this._load(!0),this.refreshMs),this._ticker=window.setInterval(()=>this._tick+=1,3e4)}disconnectedCallback(){super.disconnectedCallback(),this._sizer&&(this._sizer.disconnect(),this._sizer=void 0),window.clearInterval(this._refresh),window.clearInterval(this._ticker)}willUpdate(e){if(e.has("_config")){const e=this._config,t=e&&"auto"===e.theme?"auto":"glass";this.getAttribute("theme")!==t&&this.setAttribute("theme",t),this.classList.toggle("ss-still",Boolean(e&&!1===e.animations))}this._load(!1)}shouldUpdate(e){const t=Boolean(this.hass&&this.hass.themes&&!0===this.hass.themes.darkMode);if(this.hasAttribute("dark")!==t&&this.toggleAttribute("dark",t),e.size>1||!e.has("hass"))return!0;const i=e.get("hass");if(!i||!this.hass||!this._day)return!0;const s=this._config?this._config.language:void 0;if(Ke(i,s)!==Ke(this.hass,s)||Ye(i)!==Ye(this.hass))return!0;const o=Object.values(this._day.entities);for(const e of this._day.managed_loads||[])o.push(...Object.values(e.entities));for(const e of o)if(i.states[e]!==this.hass.states[e])return!0;return!1}_load(e){if(!this.hass||!this._config||this._loading)return;const t=this._config.entry_id||null;if(!e){if(this._day&&this._loadedEntry===t)return;if(this._failed&&this._loadedEntry===t&&Date.now()<this._retryAt)return}this._loading=!0,this._loadedEntry=t,Be(this.hass,t||void 0).then(e=>{this._day=e,this._failed=!1}).catch(()=>{e&&this._day||(this._day=void 0,this._failed=!0,this._retryAt=Date.now()+3e4,window.setTimeout(()=>this.requestUpdate(),30100))}).then(()=>{this._loading=!1})}_pulsing(e){const t=Date.now(),i={};for(const t of e.loads)i[t.id]=`${t.state}/${t.running}`;const s=this._states;if(this._states=i,s)for(const e of Object.keys(i))void 0!==s[e]&&s[e]!==i[e]&&0!==s[e].indexOf("null/")&&0!==i[e].indexOf("null/")&&(this._changed[e]=t,window.setTimeout(()=>this.requestUpdate(),3250));const o=new Set;for(const e of Object.keys(this._changed))t-this._changed[e]<3200?o.add(e):delete this._changed[e];return o}render(){try{const e=this._renderCard();return this._lastError=void 0,e}catch(e){const t=e instanceof Error?e.message:String(e);return t!==this._lastError&&(this._lastError=t,console.error("SolarSplit: the card could not be drawn",e)),Y`<ha-card>
        <div class="message">
          <b>${Je(this._lang,"render_error")}</b>
          <code>${t}</code>
        </div>
      </ha-card>`}}_renderCard(){const e=this._lang,t=this._config;if(!this.hass||!t||!this._resolved)return Y``;if(!this._day)return Y`<ha-card>
        <div class="message">
          ${this._failed?Y`<b>${Je(e,"error")}</b>${Je(e,"error_hint")}`:Je(e,"loading")}
        </div>
      </ha-card>`;const i=ct(this.hass,this._day,"7d"===t.period?"7d":"today"),s=Date.now(),o=function(e,t,i){const s=e.slot_minutes||5,o=Array.isArray(e.slots)?e.slots:[];if(!o.length)return null;let r=360,n=1200;o.forEach((e,t)=>{e&&null!==e.production&&e.production>0&&(r=Math.min(r,60*Math.floor(t*s/60)),n=Math.max(n,60*Math.ceil((t+1)*s/60)))}),n=Math.min(n,o.length*s);const a=Math.max(1,Math.round(15/s)),l=[],d=new Set;for(let e=r;e<n;e+=a*s){const t=Math.round(e/s),i=o.slice(t,t+a).filter(e=>Boolean(e)&&e.seconds>0),r={start:e,known:i.length>0,production:null,export:0,import:0,loads:{},avoidable:0,surplus:0,taken:{}};if(i.length){const e=i.filter(e=>null!==e.production);e.length&&(r.production=nt(e,e=>e.production||0)),r.export=nt(i,e=>e.export||0),r.import=nt(i,e=>e.import||0);const t=new Set;for(const e of i)for(const i of Object.keys(e.loads||{}))t.add(i);let s=0;t.forEach(e=>{const t=nt(i,t=>t.loads&&t.loads[e]||0);t<=0||(r.loads[e]=t,s+=t)}),r.surplus=Math.max(s+r.export-r.import,0),r.avoidable=Math.min(nt(i,e=>e.avoidable_spill||0),r.export);const o=s>0?Math.min(1,r.surplus/s):0;for(const e of Object.keys(r.loads))r.taken[e]=r.loads[e]*o,r.loads[e]>=rt&&d.add(e)}l.push(r)}if(!l.some(e=>e.known))return null;const c=Date.parse(e.start),u=Number.isFinite(c)?(t-c)/6e4:NaN,p=e=>i.indexOf(e)<0?i.length:i.indexOf(e);return{buckets:l,from:r,to:n,now:u>=r&&u<=n?u:null,peak:l.reduce((e,t)=>Math.max(e,t.surplus),0),importPeak:l.reduce((e,t)=>Math.max(e,t.import),0),loads:Array.from(d).sort((e,t)=>p(e)-p(t)||(e<t?-1:1)),names:e.loads||{},avoidable:l.some(e=>e.avoidable>=rt),exported:l.some(e=>e.export-e.avoidable>=rt),grid:l.some(e=>e.import>=rt)}}(this._day,s,i.loads.map(e=>e.id)),r=this._probe&&o&&this._probe.index<o.buckets.length?this._probe:null,n={lang:e,model:i,title:t.title||Je(e,"title"),now:s,line:o,hour12:st(this.hass,e),probe:r,setProbe:this._setProbe,pulsing:this._pulsing(i),open:this._open},a=this._resolved.sections.filter(Ne).map(e=>Zt[e.type][e.style](n,e)).filter(e=>e!==Q);return Y`<ha-card>
      ${a.length?Y`<div class="sections">${a}</div>`:Y`<div class="message">${Je(e,"nothing")}</div>`}
    </ha-card>`}}Jt.properties={hass:{attribute:!1},_config:{state:!0},_day:{state:!0},_failed:{state:!0},_tick:{state:!0},_probe:{state:!0}},Jt.styles=Yt;const Qt=2;let ei=class{constructor(e){}get _$AU(){return this._$AM._$AU}_$AT(e,t,i){this._$Ct=e,this._$AM=t,this._$Ci=i}_$AS(e,t){return this.update(e,t)}update(e,t){return this.render(...t)}};const{I:ti}=he,ii=e=>e,si=()=>document.createComment(""),oi=(e,t,i)=>{var s;const o=e._$AA.parentNode,r=void 0===t?e._$AB:t._$AA;if(void 0===i){const t=o.insertBefore(si(),r),s=o.insertBefore(si(),r);i=new ti(t,s,e,e.options)}else{const t=i._$AB.nextSibling,n=i._$AM,a=n!==e;if(a){let t;null===(s=i._$AQ)||void 0===s||s.call(i,e),i._$AM=e,void 0!==i._$AP&&(t=e._$AU)!==n._$AU&&i._$AP(t)}if(t!==r||a){let e=i._$AA;for(;e!==t;){const t=ii(e).nextSibling;ii(o).insertBefore(e,r),e=t}}}return i},ri=(e,t,i=e)=>(e._$AI(t,i),e),ni={},ai=(e,t=ni)=>e._$AH=t,li=e=>{e._$AR(),e._$AA.remove()},di=(e,t,i)=>{const s=new Map;for(let o=t;o<=i;o++)s.set(e[o],o);return s},ci=(e=>(...t)=>({_$litDirective$:e,values:t}))(class extends ei{constructor(e){if(super(e),e.type!==Qt)throw Error("repeat() can only be used in text expressions")}dt(e,t,i){let s;void 0===i?i=t:void 0!==t&&(s=t);const o=[],r=[];let n=0;for(const t of e)o[n]=s?s(t,n):n,r[n]=i(t,n),n++;return{values:r,keys:o}}render(e,t,i){return this.dt(e,t,i).values}update(e,[t,i,s]){var o;const r=(e=>e._$AH)(e),{values:n,keys:a}=this.dt(t,i,s);if(!Array.isArray(r))return this.ut=a,n;const l=null!==(o=this.ut)&&void 0!==o?o:this.ut=[],d=[];let c,u,p=0,h=r.length-1,g=0,f=n.length-1;for(;p<=h&&g<=f;)if(null===r[p])p++;else if(null===r[h])h--;else if(l[p]===a[g])d[g]=ri(r[p],n[g]),p++,g++;else if(l[h]===a[f])d[f]=ri(r[h],n[f]),h--,f--;else if(l[p]===a[f])d[f]=ri(r[p],n[f]),oi(e,d[f+1],r[p]),p++,f--;else if(l[h]===a[g])d[g]=ri(r[h],n[g]),oi(e,r[p],r[h]),h--,g++;else if(void 0===c&&(c=di(a,g,f),u=di(l,p,h)),c.has(l[p]))if(c.has(l[h])){const t=u.get(a[g]),i=void 0!==t?r[t]:null;if(null===i){const t=oi(e,r[p]);ri(t,n[g]),d[g]=t}else d[g]=ri(i,n[g]),oi(e,r[p],i),r[t]=null;g++}else li(r[h]),h--;else li(r[p]),p++;for(;g<=f;){const t=oi(e,d[f+1]);ri(t,n[g]),d[g++]=t}for(;p<=h;){const e=r[p++];null!==e&&li(e)}return this.ut=a,ai(e,d),J}}),ui="#3D8BFF",pi="#FFB547",hi="#2DD4BF",gi="#A78BFA";function fi(e){return Y`<svg class="thumb" viewBox="0 0 48 30" aria-hidden="true" fill="none">${e}</svg>`}const _i={"header.full":fi(K`
    <rect x="4" y="9" width="11" height="11" rx="3.5" fill=${ui} opacity="0.35"></rect>
    <rect x="19" y="10" width="14" height="3.5" rx="1.7" fill="currentColor"></rect>
    <rect x="19" y="16" width="10" height="2.5" rx="1.2" fill="currentColor" opacity="0.4"></rect>
    <rect x="35" y="11.5" width="9" height="6" rx="3" fill=${hi} opacity="0.6"></rect>
  `),"header.minimal":fi(K`
    <rect x="4" y="13" width="18" height="3.5" rx="1.7" fill="currentColor"></rect>
    <circle cx="36" cy="14.8" r="2" fill=${hi}></circle>
    <rect x="40" y="13.5" width="5" height="2.5" rx="1.2" fill="currentColor" opacity="0.4"></rect>
  `),"hero.rings":fi(K`
    <circle cx="24" cy="15" r="12" stroke=${pi} stroke-width="2.4" stroke-dasharray="58 80" transform="rotate(-90 24 15)"></circle>
    <circle cx="24" cy="15" r="8.4" stroke=${ui} stroke-width="2.4" stroke-dasharray="44 60" transform="rotate(-90 24 15)"></circle>
    <circle cx="24" cy="15" r="4.8" stroke=${hi} stroke-width="2.4" stroke-dasharray="20 40" transform="rotate(-90 24 15)"></circle>
  `),"hero.gauge":fi(K`
    <path d="M12.7 24.3 A13 13 0 1 1 35.3 24.3" stroke="currentColor" opacity="0.25" stroke-width="3" stroke-linecap="round"></path>
    <path d="M12.7 24.3 A13 13 0 0 1 30 6.5" stroke=${ui} stroke-width="3" stroke-linecap="round"></path>
    <rect x="20" y="15" width="8" height="4" rx="2" fill="currentColor"></rect>
  `),"hero.curve":fi(K`
    <path d="M4 24 C12 24 14 7 24 7 S36 24 44 24 Z" fill=${ui} opacity="0.45"></path>
    <path d="M4 24 C12 24 14 7 24 7 S36 24 44 24" stroke=${pi} stroke-width="1.6"></path>
    <path d="M4 24h40" stroke="currentColor" opacity="0.3"></path>
  `),"hero.number":fi(K`
    <rect x="13" y="8" width="16" height="11" rx="3" fill="currentColor"></rect>
    <rect x="31" y="13" width="5" height="6" rx="1.5" fill="currentColor" opacity="0.4"></rect>
    <rect x="15" y="22" width="18" height="2.5" rx="1.2" fill="currentColor" opacity="0.4"></rect>
  `),"split_now.bar":fi(K`
    <rect x="4" y="11" width="19" height="6" rx="3" fill=${ui}></rect>
    <rect x="24" y="11" width="12" height="6" rx="3" fill=${ui} opacity="0.55"></rect>
    <rect x="37" y="11" width="7" height="6" rx="3" fill=${pi} opacity="0.7"></rect>
    <rect x="4" y="21" width="12" height="2.5" rx="1.2" fill="currentColor" opacity="0.4"></rect>
    <rect x="20" y="21" width="12" height="2.5" rx="1.2" fill="currentColor" opacity="0.4"></rect>
  `),"split_now.flow":fi(K`
    <circle cx="8" cy="15" r="4" fill=${pi}></circle>
    <path d="M14 15h5" stroke="currentColor" opacity="0.5" stroke-width="1.5"></path>
    <rect x="20" y="11" width="10" height="8" rx="4" fill=${ui}></rect>
    <rect x="32" y="11" width="10" height="8" rx="4" fill=${ui} opacity="0.55"></rect>
  `),"loads.bars":fi(K`
    <rect x="4" y="6" width="16" height="2.5" rx="1.2" fill="currentColor"></rect>
    <rect x="4" y="10.5" width="40" height="3" rx="1.5" fill="currentColor" opacity="0.2"></rect>
    <rect x="4" y="10.5" width="40" height="3" rx="1.5" fill=${hi}></rect>
    <rect x="4" y="18" width="12" height="2.5" rx="1.2" fill="currentColor"></rect>
    <rect x="4" y="22.5" width="40" height="3" rx="1.5" fill="currentColor" opacity="0.2"></rect>
    <rect x="4" y="22.5" width="22" height="3" rx="1.5" fill=${ui}></rect>
  `),"loads.priorities":fi(K`
    <circle cx="7" cy="8" r="2.2" fill=${hi}></circle>
    <rect x="12" y="6.7" width="18" height="2.6" rx="1.3" fill="currentColor"></rect>
    <rect x="36" y="6.7" width="8" height="2.6" rx="1.3" fill="currentColor" opacity="0.4"></rect>
    <circle cx="7" cy="15" r="2.2" fill=${pi}></circle>
    <rect x="12" y="13.7" width="14" height="2.6" rx="1.3" fill="currentColor"></rect>
    <rect x="36" y="13.7" width="8" height="2.6" rx="1.3" fill="currentColor" opacity="0.4"></rect>
    <circle cx="7" cy="22" r="2.2" stroke="currentColor" opacity="0.6" stroke-width="1.2"></circle>
    <rect x="12" y="20.7" width="16" height="2.6" rx="1.3" fill="currentColor"></rect>
  `),"loads.rings":fi(K`
    <circle cx="10" cy="15" r="5.5" stroke=${hi} stroke-width="2.2"></circle>
    <circle cx="24" cy="15" r="5.5" stroke=${ui} stroke-width="2.2" stroke-dasharray="22 40" transform="rotate(-90 24 15)"></circle>
    <circle cx="38" cy="15" r="5.5" stroke=${ui} stroke-width="2.2" stroke-dasharray="10 40" transform="rotate(-90 38 15)"></circle>
  `),"figures.tiles":fi(K`
    <rect x="4" y="4" width="19" height="10" rx="2.5" fill="currentColor" opacity="0.22"></rect>
    <rect x="25" y="4" width="19" height="10" rx="2.5" fill="currentColor" opacity="0.22"></rect>
    <rect x="4" y="16" width="19" height="10" rx="2.5" fill="currentColor" opacity="0.22"></rect>
    <rect x="25" y="16" width="19" height="10" rx="2.5" fill="currentColor" opacity="0.22"></rect>
    <rect x="7" y="8" width="9" height="3" rx="1.5" fill=${hi}></rect>
    <rect x="28" y="8" width="9" height="3" rx="1.5" fill=${pi}></rect>
    <rect x="7" y="20" width="9" height="3" rx="1.5" fill=${gi}></rect>
    <rect x="28" y="20" width="9" height="3" rx="1.5" fill="currentColor"></rect>
  `),"figures.row":fi(K`
    <rect x="4" y="9" width="12" height="12" rx="2.5" fill="currentColor" opacity="0.22"></rect>
    <rect x="18" y="9" width="12" height="12" rx="2.5" fill="currentColor" opacity="0.22"></rect>
    <rect x="32" y="9" width="12" height="12" rx="2.5" fill="currentColor" opacity="0.22"></rect>
    <rect x="6.5" y="14" width="7" height="3" rx="1.5" fill=${hi}></rect>
    <rect x="20.5" y="14" width="7" height="3" rx="1.5" fill=${pi}></rect>
    <rect x="34.5" y="14" width="7" height="3" rx="1.5" fill=${gi}></rect>
  `),"figures.inline":fi(K`
    <rect x="5" y="11" width="9" height="4" rx="2" fill=${hi}></rect>
    <rect x="19.5" y="11" width="9" height="4" rx="2" fill=${pi}></rect>
    <rect x="34" y="11" width="9" height="4" rx="2" fill=${gi}></rect>
    <rect x="5" y="18" width="9" height="2" rx="1" fill="currentColor" opacity="0.4"></rect>
    <rect x="19.5" y="18" width="9" height="2" rx="1" fill="currentColor" opacity="0.4"></rect>
    <rect x="34" y="18" width="9" height="2" rx="1" fill="currentColor" opacity="0.4"></rect>
  `),"timeline.strip":fi(K`
    <rect x="4" y="11" width="40" height="8" rx="4" fill="currentColor" opacity="0.18"></rect>
    <rect x="10" y="11" width="12" height="8" fill=${ui}></rect>
    <rect x="22" y="11" width="8" height="8" fill=${pi} opacity="0.7"></rect>
    <rect x="30" y="11" width="5" height="8" fill=${gi}></rect>
    <path d="M33 8v14" stroke="currentColor" stroke-width="1.4"></path>
  `),"timeline.curve":fi(K`
    <path d="M4 22 C12 22 15 10 24 10 S36 22 44 22 Z" fill=${ui} opacity="0.45"></path>
    <path d="M4 22h40" stroke="currentColor" opacity="0.3"></path>
    <path d="M31 7v17" stroke="currentColor" stroke-width="1.4"></path>
  `),"footer.sentence":fi(K`
    <circle cx="8" cy="12" r="3" stroke=${ui} stroke-width="1.5"></circle>
    <rect x="14" y="10" width="30" height="2.6" rx="1.3" fill="currentColor" opacity="0.6"></rect>
    <rect x="14" y="16" width="22" height="2.6" rx="1.3" fill="currentColor" opacity="0.6"></rect>
  `),"footer.last_decision":fi(K`
    <circle cx="9" cy="15" r="5" stroke=${ui} stroke-width="1.5"></circle>
    <path d="M9 12v3l2 1.3" stroke=${ui} stroke-width="1.5" stroke-linecap="round"></path>
    <rect x="18" y="10" width="18" height="3" rx="1.5" fill="currentColor"></rect>
    <rect x="18" y="16.5" width="12" height="2.5" rx="1.2" fill="currentColor" opacity="0.4"></rect>
  `),"preset.rings":fi(K`
    <circle cx="13" cy="15" r="8" stroke=${pi} stroke-width="2" stroke-dasharray="38 60" transform="rotate(-90 13 15)"></circle>
    <circle cx="13" cy="15" r="5" stroke=${hi} stroke-width="2" stroke-dasharray="20 40" transform="rotate(-90 13 15)"></circle>
    <rect x="26" y="8" width="18" height="3" rx="1.5" fill=${ui}></rect>
    <rect x="26" y="14" width="18" height="2.5" rx="1.2" fill="currentColor" opacity="0.4"></rect>
    <rect x="26" y="19.5" width="12" height="2.5" rx="1.2" fill="currentColor" opacity="0.4"></rect>
  `),"preset.cockpit":fi(K`
    <path d="M7 19 A8 8 0 1 1 21 19" stroke=${ui} stroke-width="2.4" stroke-linecap="round"></path>
    <rect x="27" y="6" width="8" height="7" rx="2" fill="currentColor" opacity="0.25"></rect>
    <rect x="36.5" y="6" width="8" height="7" rx="2" fill="currentColor" opacity="0.25"></rect>
    <rect x="27" y="15" width="8" height="7" rx="2" fill="currentColor" opacity="0.25"></rect>
    <rect x="36.5" y="15" width="8" height="7" rx="2" fill="currentColor" opacity="0.25"></rect>
    <rect x="4" y="24.5" width="40" height="2.5" rx="1.2" fill=${pi} opacity="0.6"></rect>
  `),"preset.river":fi(K`
    <path d="M4 20 C12 20 14 6 24 6 S36 20 44 20 Z" fill=${ui} opacity="0.45"></path>
    <path d="M4 20 C12 20 14 6 24 6 S36 20 44 20" stroke=${pi} stroke-width="1.5"></path>
    <rect x="4" y="23.5" width="40" height="2.5" rx="1.2" fill="currentColor" opacity="0.4"></rect>
  `),"preset.custom":fi(K`
    <path d="M6 9h36M6 15h36M6 21h36" stroke="currentColor" opacity="0.35" stroke-width="1.5" stroke-linecap="round"></path>
    <circle cx="16" cy="9" r="2.6" fill=${ui}></circle>
    <circle cx="31" cy="15" r="2.6" fill=${pi}></circle>
    <circle cx="21" cy="21" r="2.6" fill=${hi}></circle>
  `)},mi=Y`<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
    <circle cx="9" cy="6" r="1.7"></circle>
    <circle cx="15" cy="6" r="1.7"></circle>
    <circle cx="9" cy="12" r="1.7"></circle>
    <circle cx="15" cy="12" r="1.7"></circle>
    <circle cx="9" cy="18" r="1.7"></circle>
    <circle cx="15" cy="18" r="1.7"></circle>
  </svg>`,vi=Y`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true">
    <path d="M3 3l18 18M10.6 6.2A9.6 9.6 0 0 1 12 6c5 0 8.5 4 9.5 6a13 13 0 0 1-2.6 3.4M6.4 7.6A13 13 0 0 0 2.5 12c1 2 4.5 6 9.5 6a9.6 9.6 0 0 0 3.6-.700"></path>
    <path d="M9.9 10a3 3 0 0 0 4.1 4.1"></path>
  </svg>`,yi=Y`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
    <path d="M6 9l6 6 6-6"></path>
  </svg>`;class bi extends _e{constructor(){super(...arguments),this._config={},this._open=null,this._dragging=null,this._order=null,this._asked=!1,this._dragMove=e=>{if(!this._dragging||!this._order)return;const t=Array.from(this.renderRoot.querySelectorAll(".row"));let i=t.length-1;for(let s=0;s<t.length;s+=1){const o=t[s].getBoundingClientRect();if(e.clientY<o.top+o.height/2){i=s;break}}const s=this._order.indexOf(this._dragging);if(s<0||s===i)return;const o=[...this._order];o.splice(i,0,o.splice(s,1)[0]),this._order=o},this._dragEnd=()=>{this._dragStop();const e=this._order,t=e&&e.join()!==this._shownOrder().join();this._dragging=null,this._order=null,e&&t&&this._reorder(e)}}setConfig(e){this._config={...e}}willUpdate(){if(!this.hass)return;var e;this._asked||(this._asked=!0,(e=this.hass,e.callWS({type:"solarsplit/entries"})).then(e=>this._entries=e).catch(()=>this._entries=[]));const t=this._config.entry_id||null;this._askedEntry!==t&&(this._askedEntry=t,Be(this.hass,t||void 0).then(e=>this._day=e).catch(()=>this._day=void 0))}get _lang(){return Ke(this.hass,this._config.language)}get _resolved(){return Pe(this._config)}_emit(e){this._config=e,this.dispatchEvent(new CustomEvent("config-changed",{detail:{config:e},bubbles:!0,composed:!0}))}_set(e,t){const i={...this._config};""===t||null==t||t===Ce[e]?delete i[e]:i[e]=t,this._emit(i)}_saveSections(e,t=this._resolved.preset){this._emit(Fe(this._config,t,e))}_pickPreset(e){const t="custom"===e?this._resolved.sections:Ee[e].map(e=>({...e}));this._emit(Fe(this._config,e,t))}_change(e,t){const i=this._resolved.sections.map(e=>({...e})),s=i.find(t=>t.type===e);s&&(t(s),this._saveSections(i))}_hide(e){this._open===e&&(this._open=null),this._change(e,e=>e.hidden=!0)}_add(e){const t=this._resolved.sections.map(e=>({...e})),i=t.find(t=>t.type===e);if(!i)return;delete i.hidden;const s=t.filter(e=>e!==i),o=s.filter(e=>!e.hidden);this._saveSections([...o,i,...s.filter(e=>e.hidden)])}_reorder(e){const t=this._resolved.sections;this._saveSections([...e.map(e=>t.find(t=>t.type===e)),...t.filter(e=>e.hidden)])}_shownOrder(){return this._resolved.sections.filter(e=>!e.hidden).map(e=>e.type)}_handleKey(e,t){const i="ArrowUp"===e.key?-1:"ArrowDown"===e.key?1:0;if(!i)return;e.preventDefault();const s=this._shownOrder(),o=s.indexOf(t),r=o+i;o<0||r<0||r>=s.length||(s.splice(r,0,s.splice(o,1)[0]),this._reorder(s))}_dragStart(e,t){"mouse"===e.pointerType&&0!==e.button||(e.preventDefault(),this._dragStop(),this._dragging=t,this._order=this._shownOrder(),window.addEventListener("pointermove",this._dragMove),window.addEventListener("pointerup",this._dragEnd),window.addEventListener("pointercancel",this._dragEnd))}_dragStop(){window.removeEventListener("pointermove",this._dragMove),window.removeEventListener("pointerup",this._dragEnd),window.removeEventListener("pointercancel",this._dragEnd)}disconnectedCallback(){super.disconnectedCallback(),this._dragStop(),this._dragging=null,this._order=null}_entrySelector(){const e=this._lang,t=Je(e,"ed_entry");if(customElements.get("ha-selector"))return Y`<ha-selector
        .hass=${this.hass}
        .selector=${{config_entry:{integration:"solarsplit"}}}
        .value=${this._config.entry_id}
        .label=${t}
        .required=${!1}
        @value-changed=${e=>{e.stopPropagation(),this._set("entry_id",e.detail.value)}}
      ></ha-selector>`;const i=this._entries||[];return Y`<label class="field">
      <span>${t}</span>
      <select
        data-key="entry_id"
        @change=${e=>this._set("entry_id",e.target.value)}
      >
        <option value="" ?selected=${!this._config.entry_id}>
          ${1===i.length?`${i[0].title} ${Je(e,"ed_only_entry")}`:"—"}
        </option>
        ${i.map(e=>Y`<option value=${e.entry_id} ?selected=${e.entry_id===this._config.entry_id}>
              ${e.title}
            </option>`)}
      </select>
    </label>`}_choice(e,t,i,s,o={}){return Y`<button
      type="button"
      class="choice ${i?"on":""} ${o.thumb?"pic":""}"
      data-choice=${e}
      aria-pressed=${i?"true":"false"}
      aria-label=${t}
      @click=${s}
    >
      <span class="in">
        ${o.thumb||Q}
        <span class="txt">${t}</span>
      </span>
    </button>`}_summary(e){const t=this._lang,i=Je(t,`style_${e.style}`);if("hero"===e.type)return`${i} · ${Je(t,`metric_${e.metric||"day_score"}`)}`;if("figures"===e.type)return`${i} · ${Je(t,"ed_count",{count:Ue(e).length,total:xe.length})}`;if("loads"===e.type&&e.loads){const s=this._day&&this._day.managed_loads?this._day.managed_loads.length:e.loads.length;return`${i} · ${Je(t,"ed_count",{count:e.loads.length,total:s})}`}return i}_options(e){const t=this._lang,i=e.type,s=this._resolved.sections.find(e=>"hero"===e.type);return Y`<div class="body">
      <div class="label">${Je(t,"ed_style")}</div>
      <div class="choices styles" role="group" aria-label=${Je(t,"ed_style")}>
        ${ye[i].map(o=>"timeline"===i&&"curve"===o&&s&&"curve"===s.style&&!s.hidden?Q:this._choice(`${i}.${o}`,Je(t,`style_${o}`),e.style===o,()=>this._change(i,e=>e.style=o),{thumb:_i[`${i}.${o}`]}))}
      </div>
      ${"hero"===i?Y`<div class="label">${Je(t,"ed_metric")}</div>
            <div class="choices" role="group" aria-label=${Je(t,"ed_metric")}>
              ${be.map(s=>this._choice(`metric.${s}`,Je(t,`metric_${s}`),(e.metric||"day_score")===s,()=>this._change(i,e=>e.metric=s)))}
            </div>`:Q}
      ${"loads"===i?this._loadOptions(e):Q}
      ${"figures"===i?this._figureOptions(e):Q}
    </div>`}_loadOptions(e){const t=this._lang,i=this._day&&this._day.managed_loads||[],s=e.loads,o=(e,t)=>this._change("loads",i=>{const s=(i.loads||[]).filter(i=>i!==e&&i!==t);(i.loads||[]).length!==s.length||s.push(e),s.length?i.loads=s:delete i.loads});return Y`<div class="label">${Je(t,"ed_loads")}</div>
      <div class="choices" role="group" aria-label=${Je(t,"ed_loads")}>
        ${this._choice("loads.all",Je(t,"ed_loads_all"),!s,()=>this._change("loads",e=>delete e.loads))}
        ${i.map(e=>this._choice(`loads.${e.name}`,e.name,Boolean(s&&(s.includes(e.id)||s.includes(e.name))),()=>o(e.id,e.name)))}
      </div>
      ${i.length?Q:Y`<p class="hint">${Je(t,"ed_loads_none")}</p>`}`}_figureOptions(e){const t=this._lang,i=Ue(e),s=e=>this._change("figures",t=>{const i=Ue(t),s=i.includes(e)?i.filter(t=>t!==e):[...i,e];s.length&&(t.figures=s)});return Y`<div class="label">${Je(t,"ed_figures")}</div>
      <div class="choices" role="group" aria-label=${Je(t,"ed_figures")}>
        ${xe.map(e=>this._choice(`figures.${e}`,Je(t,`figure_${e}`),i.includes(e),()=>s(e)))}
      </div>`}_row(e){const t=this._lang,i=e.type,s=Je(t,`section_${i}`),o=this._open===i,r=()=>{this._open=o?null:i};return Y`<div
      class="row ${o?"open":""} ${this._dragging===i?"dragging":""}"
      role="listitem"
      data-section=${i}
    >
      <div class="line">
        <button
          type="button"
          class="icon handle"
          aria-label=${Je(t,"ed_move",{name:s})}
          title=${Je(t,"ed_move",{name:s})}
          @pointerdown=${e=>this._dragStart(e,i)}
          @keydown=${e=>this._handleKey(e,i)}
        >
          <span class="in">${mi}</span>
        </button>
        <div class="what" @click=${r}>
          <div class="name">${s}</div>
          <div class="sum" data-summary=${i}>${this._summary(e)}</div>
        </div>
        <button
          type="button"
          class="icon hide"
          aria-label=${Je(t,"ed_hide",{name:s})}
          title=${Je(t,"ed_hide",{name:s})}
          @click=${()=>this._hide(i)}
        >
          <span class="in">${vi}</span>
        </button>
        <button
          type="button"
          class="icon expand"
          aria-expanded=${o?"true":"false"}
          aria-label=${Je(t,o?"ed_collapse":"ed_expand",{name:s})}
          title=${Je(t,o?"ed_collapse":"ed_expand",{name:s})}
          @click=${r}
        >
          <span class="in">${yi}</span>
        </button>
      </div>
      ${o?this._options(e):Q}
    </div>`}_segment(e,t,i){const s=this._lang,o=void 0===this._config[e]?Ce[e]:this._config[e];return Y`<div class="label">${Je(s,t)}</div>
      <div class="choices" role="group" aria-label=${Je(s,t)}>
        ${i.map(t=>this._choice(`${e}.${t}`,Je(s,`ed_${e}_${t}`),o===t,()=>this._set(e,t)))}
      </div>`}render(){if(!this.hass)return Y``;const e=this._lang,t=this._config,i=this._resolved,s=i.sections.filter(e=>!e.hidden),o=this._order?this._order.map(e=>s.find(t=>t.type===e)).filter(Boolean):s,r=i.sections.filter(e=>e.hidden),n=!1!==t.animations;return Y`<div class="form">
      ${this._entrySelector()}
      <label class="field">
        <span>${Je(e,"ed_title")}</span>
        <input
          type="text"
          data-key="title"
          placeholder=${Je(e,"title")}
          .value=${t.title||""}
          @change=${e=>this._set("title",e.target.value.trim())}
        />
      </label>

      <div class="group">
        <div class="label">${Je(e,"ed_preset")}</div>
        <div class="choices presets" role="group" aria-label=${Je(e,"ed_preset")}>
          ${$e.map(t=>this._choice(`preset.${t}`,Je(e,`ed_preset_${t}`),i.preset===t,()=>this._pickPreset(t),{thumb:_i[`preset.${t}`]}))}
        </div>
      </div>

      <div class="group">
        <div class="label">${Je(e,"ed_sections")}</div>
        <p class="hint">${Je(e,"ed_sections_hint")}</p>
        <div class="list" role="list">
          ${ci(o,e=>e.type,e=>this._row(e))}
        </div>
        ${r.length?Y`<div class="label minor">${Je(e,"ed_hidden")}</div>
              <div class="choices adds">
                ${r.map(t=>{const i=Je(e,`section_${t.type}`);return Y`<button
                    type="button"
                    class="choice add"
                    data-add=${t.type}
                    aria-label=${Je(e,"ed_add",{name:i})}
                    @click=${()=>this._add(t.type)}
                  >
                    <span class="in"><span class="txt">+ ${i}</span></span>
                  </button>`})}
              </div>`:Q}
      </div>

      <details class="group appearance">
        <summary>${Je(e,"ed_appearance")}</summary>
        ${this._segment("theme","ed_theme",ke)} ${this._segment("period","ed_period",Ae)}
        ${this._segment("language","ed_language",Se)}
        <div class="label">${Je(e,"ed_animations")}</div>
        <div class="choices" role="group" aria-label=${Je(e,"ed_animations")}>
          ${this._choice("animations.on",Je(e,"ed_on"),n,()=>this._set("animations",!0))}
          ${this._choice("animations.off",Je(e,"ed_off"),!n,()=>this._set("animations",!1))}
        </div>
      </details>

      ${i.warnings.length?Y`<div class="warnings" role="status">
            <b>${Je(e,"ed_warnings")}</b>
            <ul>
              ${i.warnings.map(t=>Y`<li data-warning=${t.code}>
                    ${Je(e,`warn_${t.code}`,{where:t.where})}
                  </li>`)}
            </ul>
          </div>`:Q}
    </div>`}}bi.properties={hass:{attribute:!1},_config:{state:!0},_entries:{state:!0},_day:{state:!0},_open:{state:!0},_dragging:{state:!0},_order:{state:!0}},bi.styles=p`
    .form {
      display: grid;
      grid-template-columns: minmax(0, 1fr);
      gap: 18px;
      color: var(--primary-text-color);
    }
    .field {
      display: grid;
      gap: 6px;
      font-size: 13px;
    }
    .field > span,
    .label,
    .hint {
      color: var(--secondary-text-color);
      font-size: 12px;
    }
    .label {
      margin: 0 0 8px;
      font-weight: 600;
      letter-spacing: 0.02em;
    }
    .label.minor {
      margin-top: 14px;
    }
    .body .label {
      margin-top: 14px;
    }
    .body .label:first-child {
      margin-top: 0;
    }
    .hint {
      margin: -4px 0 10px;
    }
    input[type="text"],
    select {
      font: inherit;
      font-size: 14px;
      color: var(--primary-text-color);
      background: var(--input-fill-color, var(--secondary-background-color, transparent));
      border: 1px solid var(--divider-color, rgba(127, 127, 127, 0.4));
      border-radius: 8px;
      padding: 10px 12px;
      min-height: 44px;
      box-sizing: border-box;
      width: 100%;
    }
    button {
      font: inherit;
      color: inherit;
      margin: 0;
      padding: 0;
      background: none;
      border: 0;
      cursor: pointer;
      -webkit-tap-highlight-color: transparent;
    }
    button:disabled {
      cursor: default;
    }
    input[type="text"]:focus,
    select:focus,
    button:focus {
      outline: 2px solid var(--primary-color, #006fff);
      outline-offset: 1px;
    }
    button:focus:not(:focus-visible) {
      outline: none;
    }
    .choices {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(118px, 1fr));
      gap: 8px;
    }
    .choices.presets {
      grid-template-columns: repeat(4, minmax(0, 1fr));
    }
    .choice {
      min-height: 44px;
      min-width: 44px;
      box-sizing: border-box;
      border-radius: 10px;
      border: 1px solid var(--divider-color, rgba(127, 127, 127, 0.4));
      background: var(--secondary-background-color, rgba(127, 127, 127, 0.06));
      font-size: 13px;
    }
    .choice .in {
      display: grid;
      justify-items: center;
      align-content: center;
      gap: 4px;
      min-height: 42px;
      padding: 6px 8px;
      box-sizing: border-box;
      text-align: center;
    }
    .choice.pic .in {
      padding: 8px 6px;
    }
    .choice.on {
      border-color: var(--primary-color, #006fff);
      box-shadow: inset 0 0 0 1px var(--primary-color, #006fff);
      background: rgba(0, 111, 255, 0.1);
      font-weight: 600;
    }
    .choice:disabled {
      opacity: 0.55;
    }
    .thumb {
      display: block;
      width: 48px;
      height: 30px;
    }
    .list {
      display: grid;
      grid-template-columns: minmax(0, 1fr);
      gap: 8px;
    }
    .row {
      border: 1px solid var(--divider-color, rgba(127, 127, 127, 0.4));
      border-radius: 12px;
      background: var(--card-background-color, transparent);
    }
    .row.dragging {
      border-color: var(--primary-color, #006fff);
      box-shadow: 0 6px 18px rgba(0, 0, 0, 0.25);
    }
    .line {
      display: grid;
      grid-template-columns: 44px minmax(0, 1fr) 44px 44px;
      align-items: center;
      min-height: 52px;
    }
    .icon {
      width: 44px;
      height: 44px;
      border-radius: 10px;
      color: var(--secondary-text-color);
    }
    .icon .in {
      display: grid;
      place-items: center;
      width: 44px;
      height: 44px;
    }
    .icon svg {
      width: 20px;
      height: 20px;
    }
    .handle {
      cursor: grab;
      touch-action: none;
    }
    .row.dragging .handle {
      cursor: grabbing;
    }
    .expand svg {
      transition: transform 0.2s;
    }
    .row.open .expand svg {
      transform: rotate(180deg);
    }
    .what {
      min-width: 0;
      padding: 6px 4px;
      cursor: pointer;
    }
    .name {
      font-size: 14px;
      font-weight: 600;
    }
    .sum {
      font-size: 12px;
      color: var(--secondary-text-color);
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }
    .body {
      padding: 4px 12px 14px;
      border-top: 1px solid var(--divider-color, rgba(127, 127, 127, 0.25));
      padding-top: 12px;
    }
    details {
      border: 1px solid var(--divider-color, rgba(127, 127, 127, 0.4));
      border-radius: 12px;
      padding: 0 12px;
    }
    details[open] {
      padding-bottom: 14px;
    }
    summary {
      cursor: pointer;
      font-size: 14px;
      font-weight: 600;
      min-height: 44px;
      line-height: 44px;
    }
    details .label {
      margin-top: 12px;
    }
    .warnings {
      border: 1px solid var(--warning-color, #e59a00);
      border-radius: 12px;
      padding: 10px 12px;
      font-size: 13px;
    }
    .warnings ul {
      margin: 6px 0 0;
      padding-left: 18px;
    }
    @media (prefers-reduced-motion: reduce) {
      .expand svg {
        transition: none;
      }
    }
  `;const xi=[["solarsplit-card",Jt],["solarsplit-card-editor",bi]];for(const[e,t]of xi)customElements.get(e)||customElements.define(e,t);const wi=window;wi.customCards=wi.customCards||[];const $i={type:"solarsplit-card",name:"SolarSplit",description:(document.documentElement.lang||navigator.language||"").toLowerCase().startsWith("es")?"Cómo se aprovecha el excedente: puntuación del día, reparto ahora, cargas y objetivos.":"How well the surplus is used: day score, split now, loads and objectives.",preview:!0,documentationURL:"https://github.com/horizonteroot/ha-solarsplit"};wi.customCards.some(e=>e.type===$i.type)||wi.customCards.push($i);
