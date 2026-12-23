var e,t,i,r,s,o;const a=globalThis,n=a.ShadowRoot&&(void 0===a.ShadyCSS||a.ShadyCSS.nativeShadow)&&"adoptedStyleSheets"in Document.prototype&&"replace"in CSSStyleSheet.prototype,l=Symbol(),d=new WeakMap;let c=class{constructor(e,t,i){if(this._$cssResult$=!0,i!==l)throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");this.cssText=e,this.t=t}get styleSheet(){let e=this.o;const t=this.t;if(n&&void 0===e){const i=void 0!==t&&1===t.length;i&&(e=d.get(t)),void 0===e&&((this.o=e=new CSSStyleSheet).replaceSync(this.cssText),i&&d.set(t,e))}return e}toString(){return this.cssText}};const u=e=>new c("string"==typeof e?e:e+"",void 0,l),p=(e,...t)=>{const i=1===e.length?e[0]:t.reduce((t,i,r)=>t+(e=>{if(!0===e._$cssResult$)return e.cssText;if("number"==typeof e)return e;throw Error("Value passed to 'css' function must be a 'css' function result: "+e+". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.")})(i)+e[r+1],e[0]);return new c(i,e,l)},h=n?e=>e:e=>e instanceof CSSStyleSheet?(e=>{let t="";for(const i of e.cssRules)t+=i.cssText;return u(t)})(e):e,{is:g,defineProperty:_,getOwnPropertyDescriptor:f,getOwnPropertyNames:m,getOwnPropertySymbols:v,getPrototypeOf:y}=Object,b=globalThis,x=b.trustedTypes,w=x?x.emptyScript:"",$=b.reactiveElementPolyfillSupport,k=(e,t)=>e,A={toAttribute(e,t){switch(t){case Boolean:e=e?w:null;break;case Object:case Array:e=null==e?e:JSON.stringify(e)}return e},fromAttribute(e,t){let i=e;switch(t){case Boolean:i=null!==e;break;case Number:i=null===e?null:Number(e);break;case Object:case Array:try{i=JSON.parse(e)}catch(e){i=null}}return i}},S=(e,t)=>!g(e,t),E={attribute:!0,type:String,converter:A,reflect:!1,useDefault:!1,hasChanged:S};null!==(e=Symbol.metadata)&&void 0!==e||(Symbol.metadata=Symbol("metadata")),null!==(t=b.litPropertyMetadata)&&void 0!==t||(b.litPropertyMetadata=new WeakMap);let C=class extends HTMLElement{static addInitializer(e){var t;this._$Ei(),(null!==(t=this.l)&&void 0!==t?t:this.l=[]).push(e)}static get observedAttributes(){return this.finalize(),this._$Eh&&[...this._$Eh.keys()]}static createProperty(e,t=E){if(t.state&&(t.attribute=!1),this._$Ei(),this.prototype.hasOwnProperty(e)&&((t=Object.create(t)).wrapped=!0),this.elementProperties.set(e,t),!t.noAccessor){const i=Symbol(),r=this.getPropertyDescriptor(e,i,t);void 0!==r&&_(this.prototype,e,r)}}static getPropertyDescriptor(e,t,i){var r;const{get:s,set:o}=null!==(r=f(this.prototype,e))&&void 0!==r?r:{get(){return this[t]},set(e){this[t]=e}};return{get:s,set(t){const r=null==s?void 0:s.call(this);null==o||o.call(this,t),this.requestUpdate(e,r,i)},configurable:!0,enumerable:!0}}static getPropertyOptions(e){var t;return null!==(t=this.elementProperties.get(e))&&void 0!==t?t:E}static _$Ei(){if(this.hasOwnProperty(k("elementProperties")))return;const e=y(this);e.finalize(),void 0!==e.l&&(this.l=[...e.l]),this.elementProperties=new Map(e.elementProperties)}static finalize(){if(this.hasOwnProperty(k("finalized")))return;if(this.finalized=!0,this._$Ei(),this.hasOwnProperty(k("properties"))){const e=this.properties,t=[...m(e),...v(e)];for(const i of t)this.createProperty(i,e[i])}const e=this[Symbol.metadata];if(null!==e){const t=litPropertyMetadata.get(e);if(void 0!==t)for(const[e,i]of t)this.elementProperties.set(e,i)}this._$Eh=new Map;for(const[e,t]of this.elementProperties){const i=this._$Eu(e,t);void 0!==i&&this._$Eh.set(i,e)}this.elementStyles=this.finalizeStyles(this.styles)}static finalizeStyles(e){const t=[];if(Array.isArray(e)){const i=new Set(e.flat(1/0).reverse());for(const e of i)t.unshift(h(e))}else void 0!==e&&t.push(h(e));return t}static _$Eu(e,t){const i=t.attribute;return!1===i?void 0:"string"==typeof i?i:"string"==typeof e?e.toLowerCase():void 0}constructor(){super(),this._$Ep=void 0,this.isUpdatePending=!1,this.hasUpdated=!1,this._$Em=null,this._$Ev()}_$Ev(){var e;this._$ES=new Promise(e=>this.enableUpdating=e),this._$AL=new Map,this._$E_(),this.requestUpdate(),null===(e=this.constructor.l)||void 0===e||e.forEach(e=>e(this))}addController(e){var t,i;(null!==(t=this._$EO)&&void 0!==t?t:this._$EO=new Set).add(e),void 0!==this.renderRoot&&this.isConnected&&(null===(i=e.hostConnected)||void 0===i||i.call(e))}removeController(e){var t;null===(t=this._$EO)||void 0===t||t.delete(e)}_$E_(){const e=new Map,t=this.constructor.elementProperties;for(const i of t.keys())this.hasOwnProperty(i)&&(e.set(i,this[i]),delete this[i]);e.size>0&&(this._$Ep=e)}createRenderRoot(){var e;const t=null!==(e=this.shadowRoot)&&void 0!==e?e:this.attachShadow(this.constructor.shadowRootOptions);return((e,t)=>{if(n)e.adoptedStyleSheets=t.map(e=>e instanceof CSSStyleSheet?e:e.styleSheet);else for(const i of t){const t=document.createElement("style"),r=a.litNonce;void 0!==r&&t.setAttribute("nonce",r),t.textContent=i.cssText,e.appendChild(t)}})(t,this.constructor.elementStyles),t}connectedCallback(){var e,t;null!==(e=this.renderRoot)&&void 0!==e||(this.renderRoot=this.createRenderRoot()),this.enableUpdating(!0),null===(t=this._$EO)||void 0===t||t.forEach(e=>{var t;return null===(t=e.hostConnected)||void 0===t?void 0:t.call(e)})}enableUpdating(e){}disconnectedCallback(){var e;null===(e=this._$EO)||void 0===e||e.forEach(e=>{var t;return null===(t=e.hostDisconnected)||void 0===t?void 0:t.call(e)})}attributeChangedCallback(e,t,i){this._$AK(e,i)}_$ET(e,t){var i;const r=this.constructor.elementProperties.get(e),s=this.constructor._$Eu(e,r);if(void 0!==s&&!0===r.reflect){const o=(void 0!==(null===(i=r.converter)||void 0===i?void 0:i.toAttribute)?r.converter:A).toAttribute(t,r.type);this._$Em=e,null==o?this.removeAttribute(s):this.setAttribute(s,o),this._$Em=null}}_$AK(e,t){var i,r,s;const o=this.constructor,a=o._$Eh.get(e);if(void 0!==a&&this._$Em!==a){const e=o.getPropertyOptions(a),n="function"==typeof e.converter?{fromAttribute:e.converter}:void 0!==(null===(i=e.converter)||void 0===i?void 0:i.fromAttribute)?e.converter:A;this._$Em=a;const l=n.fromAttribute(t,e.type);this[a]=null!==(s=null!=l?l:null===(r=this._$Ej)||void 0===r?void 0:r.get(a))&&void 0!==s?s:l,this._$Em=null}}requestUpdate(e,t,i,r=!1,s){var o,a;if(void 0!==e){const n=this.constructor;if(!1===r&&(s=this[e]),null!=i||(i=n.getPropertyOptions(e)),!((null!==(o=i.hasChanged)&&void 0!==o?o:S)(s,t)||i.useDefault&&i.reflect&&s===(null===(a=this._$Ej)||void 0===a?void 0:a.get(e))&&!this.hasAttribute(n._$Eu(e,i))))return;this.C(e,t,i)}!1===this.isUpdatePending&&(this._$ES=this._$EP())}C(e,t,{useDefault:i,reflect:r,wrapped:s},o){var a,n,l;i&&!(null!==(a=this._$Ej)&&void 0!==a?a:this._$Ej=new Map).has(e)&&(this._$Ej.set(e,null!==(n=null!=o?o:t)&&void 0!==n?n:this[e]),!0!==s||void 0!==o)||(this._$AL.has(e)||(this.hasUpdated||i||(t=void 0),this._$AL.set(e,t)),!0===r&&this._$Em!==e&&(null!==(l=this._$Eq)&&void 0!==l?l:this._$Eq=new Set).add(e))}async _$EP(){this.isUpdatePending=!0;try{await this._$ES}catch(e){Promise.reject(e)}const e=this.scheduleUpdate();return null!=e&&await e,!this.isUpdatePending}scheduleUpdate(){return this.performUpdate()}performUpdate(){var e,t;if(!this.isUpdatePending)return;if(!this.hasUpdated){if(null!==(e=this.renderRoot)&&void 0!==e||(this.renderRoot=this.createRenderRoot()),this._$Ep){for(const[e,t]of this._$Ep)this[e]=t;this._$Ep=void 0}const t=this.constructor.elementProperties;if(t.size>0)for(const[e,i]of t){const{wrapped:t}=i,r=this[e];!0!==t||this._$AL.has(e)||void 0===r||this.C(e,void 0,i,r)}}let i=!1;const r=this._$AL;try{i=this.shouldUpdate(r),i?(this.willUpdate(r),null===(t=this._$EO)||void 0===t||t.forEach(e=>{var t;return null===(t=e.hostUpdate)||void 0===t?void 0:t.call(e)}),this.update(r)):this._$EM()}catch(r){throw i=!1,this._$EM(),r}i&&this._$AE(r)}willUpdate(e){}_$AE(e){var t;null===(t=this._$EO)||void 0===t||t.forEach(e=>{var t;return null===(t=e.hostUpdated)||void 0===t?void 0:t.call(e)}),this.hasUpdated||(this.hasUpdated=!0,this.firstUpdated(e)),this.updated(e)}_$EM(){this._$AL=new Map,this.isUpdatePending=!1}get updateComplete(){return this.getUpdateComplete()}getUpdateComplete(){return this._$ES}shouldUpdate(e){return!0}update(e){this._$Eq&&(this._$Eq=this._$Eq.forEach(e=>this._$ET(e,this[e]))),this._$EM()}updated(e){}firstUpdated(e){}};C.elementStyles=[],C.shadowRootOptions={mode:"open"},C[k("elementProperties")]=new Map,C[k("finalized")]=new Map,null==$||$({ReactiveElement:C}),(null!==(i=b.reactiveElementVersions)&&void 0!==i?i:b.reactiveElementVersions=[]).push("2.1.2");const M=globalThis,j=e=>e,z=M.trustedTypes,O=z?z.createPolicy("lit-html",{createHTML:e=>e}):void 0,P="$lit$",N=`lit$${Math.random().toFixed(9).slice(2)}$`,U="?"+N,T=`<${U}>`,R=document,F=()=>R.createComment(""),B=e=>null===e||"object"!=typeof e&&"function"!=typeof e,q=Array.isArray,H="[ \t\n\f\r]",L=/<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g,W=/-->/g,D=/>/g,I=RegExp(`>|${H}(?:([^\\s"'>=/]+)(${H}*=${H}*(?:[^ \t\n\f\r"'\`<>=]|("|')|))|$)`,"g"),V=/'/g,G=/"/g,X=/^(?:script|style|textarea|title)$/i,Y=e=>(t,...i)=>({_$litType$:e,strings:t,values:i}),Z=Y(1),K=Y(2),J=Symbol.for("lit-noChange"),Q=Symbol.for("lit-nothing"),ee=new WeakMap,te=R.createTreeWalker(R,129);function ie(e,t){if(!q(e)||!e.hasOwnProperty("raw"))throw Error("invalid template strings array");return void 0!==O?O.createHTML(t):t}const re=(e,t)=>{const i=e.length-1,r=[];let s,o=2===t?"<svg>":3===t?"<math>":"",a=L;for(let t=0;t<i;t++){const i=e[t];let n,l,d=-1,c=0;for(;c<i.length&&(a.lastIndex=c,l=a.exec(i),null!==l);)c=a.lastIndex,a===L?"!--"===l[1]?a=W:void 0!==l[1]?a=D:void 0!==l[2]?(X.test(l[2])&&(s=RegExp("</"+l[2],"g")),a=I):void 0!==l[3]&&(a=I):a===I?">"===l[0]?(a=null!=s?s:L,d=-1):void 0===l[1]?d=-2:(d=a.lastIndex-l[2].length,n=l[1],a=void 0===l[3]?I:'"'===l[3]?G:V):a===G||a===V?a=I:a===W||a===D?a=L:(a=I,s=void 0);const u=a===I&&e[t+1].startsWith("/>")?" ":"";o+=a===L?i+T:d>=0?(r.push(n),i.slice(0,d)+P+i.slice(d)+N+u):i+N+(-2===d?t:u)}return[ie(e,o+(e[i]||"<?>")+(2===t?"</svg>":3===t?"</math>":"")),r]};class se{constructor({strings:e,_$litType$:t},i){let r;this.parts=[];let s=0,o=0;const a=e.length-1,n=this.parts,[l,d]=re(e,t);if(this.el=se.createElement(l,i),te.currentNode=this.el.content,2===t||3===t){const e=this.el.content.firstChild;e.replaceWith(...e.childNodes)}for(;null!==(r=te.nextNode())&&n.length<a;){if(1===r.nodeType){if(r.hasAttributes())for(const e of r.getAttributeNames())if(e.endsWith(P)){const t=d[o++],i=r.getAttribute(e).split(N),a=/([.?@])?(.*)/.exec(t);n.push({type:1,index:s,name:a[2],strings:i,ctor:"."===a[1]?de:"?"===a[1]?ce:"@"===a[1]?ue:le}),r.removeAttribute(e)}else e.startsWith(N)&&(n.push({type:6,index:s}),r.removeAttribute(e));if(X.test(r.tagName)){const e=r.textContent.split(N),t=e.length-1;if(t>0){r.textContent=z?z.emptyScript:"";for(let i=0;i<t;i++)r.append(e[i],F()),te.nextNode(),n.push({type:2,index:++s});r.append(e[t],F())}}}else if(8===r.nodeType)if(r.data===U)n.push({type:2,index:s});else{let e=-1;for(;-1!==(e=r.data.indexOf(N,e+1));)n.push({type:7,index:s}),e+=N.length-1}s++}}static createElement(e,t){const i=R.createElement("template");return i.innerHTML=e,i}}function oe(e,t,i=e,r){var s,o,a;if(t===J)return t;let n=void 0!==r?null===(s=i._$Co)||void 0===s?void 0:s[r]:i._$Cl;const l=B(t)?void 0:t._$litDirective$;return(null==n?void 0:n.constructor)!==l&&(null===(o=null==n?void 0:n._$AO)||void 0===o||o.call(n,!1),void 0===l?n=void 0:(n=new l(e),n._$AT(e,i,r)),void 0!==r?(null!==(a=i._$Co)&&void 0!==a?a:i._$Co=[])[r]=n:i._$Cl=n),void 0!==n&&(t=oe(e,n._$AS(e,t.values),n,r)),t}class ae{constructor(e,t){this._$AV=[],this._$AN=void 0,this._$AD=e,this._$AM=t}get parentNode(){return this._$AM.parentNode}get _$AU(){return this._$AM._$AU}u(e){var t;const{el:{content:i},parts:r}=this._$AD,s=(null!==(t=null==e?void 0:e.creationScope)&&void 0!==t?t:R).importNode(i,!0);te.currentNode=s;let o=te.nextNode(),a=0,n=0,l=r[0];for(;void 0!==l;){if(a===l.index){let t;2===l.type?t=new ne(o,o.nextSibling,this,e):1===l.type?t=new l.ctor(o,l.name,l.strings,this,e):6===l.type&&(t=new pe(o,this,e)),this._$AV.push(t),l=r[++n]}a!==(null==l?void 0:l.index)&&(o=te.nextNode(),a++)}return te.currentNode=R,s}p(e){let t=0;for(const i of this._$AV)void 0!==i&&(void 0!==i.strings?(i._$AI(e,i,t),t+=i.strings.length-2):i._$AI(e[t])),t++}}class ne{get _$AU(){var e,t;return null!==(t=null===(e=this._$AM)||void 0===e?void 0:e._$AU)&&void 0!==t?t:this._$Cv}constructor(e,t,i,r){var s;this.type=2,this._$AH=Q,this._$AN=void 0,this._$AA=e,this._$AB=t,this._$AM=i,this.options=r,this._$Cv=null===(s=null==r?void 0:r.isConnected)||void 0===s||s}get parentNode(){let e=this._$AA.parentNode;const t=this._$AM;return void 0!==t&&11===(null==e?void 0:e.nodeType)&&(e=t.parentNode),e}get startNode(){return this._$AA}get endNode(){return this._$AB}_$AI(e,t=this){e=oe(this,e,t),B(e)?e===Q||null==e||""===e?(this._$AH!==Q&&this._$AR(),this._$AH=Q):e!==this._$AH&&e!==J&&this._(e):void 0!==e._$litType$?this.$(e):void 0!==e.nodeType?this.T(e):(e=>q(e)||"function"==typeof(null==e?void 0:e[Symbol.iterator]))(e)?this.k(e):this._(e)}O(e){return this._$AA.parentNode.insertBefore(e,this._$AB)}T(e){this._$AH!==e&&(this._$AR(),this._$AH=this.O(e))}_(e){this._$AH!==Q&&B(this._$AH)?this._$AA.nextSibling.data=e:this.T(R.createTextNode(e)),this._$AH=e}$(e){var t;const{values:i,_$litType$:r}=e,s="number"==typeof r?this._$AC(e):(void 0===r.el&&(r.el=se.createElement(ie(r.h,r.h[0]),this.options)),r);if((null===(t=this._$AH)||void 0===t?void 0:t._$AD)===s)this._$AH.p(i);else{const e=new ae(s,this),t=e.u(this.options);e.p(i),this.T(t),this._$AH=e}}_$AC(e){let t=ee.get(e.strings);return void 0===t&&ee.set(e.strings,t=new se(e)),t}k(e){q(this._$AH)||(this._$AH=[],this._$AR());const t=this._$AH;let i,r=0;for(const s of e)r===t.length?t.push(i=new ne(this.O(F()),this.O(F()),this,this.options)):i=t[r],i._$AI(s),r++;r<t.length&&(this._$AR(i&&i._$AB.nextSibling,r),t.length=r)}_$AR(e=this._$AA.nextSibling,t){var i;for(null===(i=this._$AP)||void 0===i||i.call(this,!1,!0,t);e!==this._$AB;){const t=j(e).nextSibling;j(e).remove(),e=t}}setConnected(e){var t;void 0===this._$AM&&(this._$Cv=e,null===(t=this._$AP)||void 0===t||t.call(this,e))}}class le{get tagName(){return this.element.tagName}get _$AU(){return this._$AM._$AU}constructor(e,t,i,r,s){this.type=1,this._$AH=Q,this._$AN=void 0,this.element=e,this.name=t,this._$AM=r,this.options=s,i.length>2||""!==i[0]||""!==i[1]?(this._$AH=Array(i.length-1).fill(new String),this.strings=i):this._$AH=Q}_$AI(e,t=this,i,r){const s=this.strings;let o=!1;if(void 0===s)e=oe(this,e,t,0),o=!B(e)||e!==this._$AH&&e!==J,o&&(this._$AH=e);else{const r=e;let a,n;for(e=s[0],a=0;a<s.length-1;a++)n=oe(this,r[i+a],t,a),n===J&&(n=this._$AH[a]),o||(o=!B(n)||n!==this._$AH[a]),n===Q?e=Q:e!==Q&&(e+=(null!=n?n:"")+s[a+1]),this._$AH[a]=n}o&&!r&&this.j(e)}j(e){e===Q?this.element.removeAttribute(this.name):this.element.setAttribute(this.name,null!=e?e:"")}}class de extends le{constructor(){super(...arguments),this.type=3}j(e){this.element[this.name]=e===Q?void 0:e}}class ce extends le{constructor(){super(...arguments),this.type=4}j(e){this.element.toggleAttribute(this.name,!!e&&e!==Q)}}class ue extends le{constructor(e,t,i,r,s){super(e,t,i,r,s),this.type=5}_$AI(e,t=this){var i;if((e=null!==(i=oe(this,e,t,0))&&void 0!==i?i:Q)===J)return;const r=this._$AH,s=e===Q&&r!==Q||e.capture!==r.capture||e.once!==r.once||e.passive!==r.passive,o=e!==Q&&(r===Q||s);s&&this.element.removeEventListener(this.name,this,r),o&&this.element.addEventListener(this.name,this,e),this._$AH=e}handleEvent(e){var t,i;"function"==typeof this._$AH?this._$AH.call(null!==(i=null===(t=this.options)||void 0===t?void 0:t.host)&&void 0!==i?i:this.element,e):this._$AH.handleEvent(e)}}class pe{constructor(e,t,i){this.element=e,this.type=6,this._$AN=void 0,this._$AM=t,this.options=i}get _$AU(){return this._$AM._$AU}_$AI(e){oe(this,e)}}const he={I:ne},ge=M.litHtmlPolyfillSupport;null==ge||ge(se,ne),(null!==(r=M.litHtmlVersions)&&void 0!==r?r:M.litHtmlVersions=[]).push("3.3.3");const _e=globalThis;let fe=class extends C{constructor(){super(...arguments),this.renderOptions={host:this},this._$Do=void 0}createRenderRoot(){var e,t;const i=super.createRenderRoot();return null!==(e=(t=this.renderOptions).renderBefore)&&void 0!==e||(t.renderBefore=i.firstChild),i}update(e){const t=this.render();this.hasUpdated||(this.renderOptions.isConnected=this.isConnected),super.update(e),this._$Do=((e,t,i)=>{var r,s;const o=null!==(r=null==i?void 0:i.renderBefore)&&void 0!==r?r:t;let a=o._$litPart$;if(void 0===a){const e=null!==(s=null==i?void 0:i.renderBefore)&&void 0!==s?s:null;o._$litPart$=a=new ne(t.insertBefore(F(),e),e,void 0,null!=i?i:{})}return a._$AI(e),a})(t,this.renderRoot,this.renderOptions)}connectedCallback(){var e;super.connectedCallback(),null===(e=this._$Do)||void 0===e||e.setConnected(!0)}disconnectedCallback(){var e;super.disconnectedCallback(),null===(e=this._$Do)||void 0===e||e.setConnected(!1)}render(){return J}};fe._$litElement$=!0,fe.finalized=!0,null===(s=_e.litElementHydrateSupport)||void 0===s||s.call(_e,{LitElement:fe});const me=_e.litElementPolyfillSupport;null==me||me({LitElement:fe}),(null!==(o=_e.litElementVersions)&&void 0!==o?o:_e.litElementVersions=[]).push("4.2.2");const ve=["header","hero","split_now","loads","figures","timeline","footer"],ye={header:["full","minimal"],hero:["rings","gauge","curve","number"],split_now:["bar","flow"],loads:["bars","priorities","rings"],figures:["tiles","row","inline"],timeline:["strip","curve"],footer:["sentence","last_decision"]},be=["day_score","solar_use","objectives_met"],xe=["savings","avoidable_spill","grid_with_sun","budget","solar_used","production","curtailed"],we={tiles:["savings","avoidable_spill","grid_with_sun","budget"],row:["savings","avoidable_spill","grid_with_sun"],inline:["savings","avoidable_spill","grid_with_sun"]},$e=["rings","cockpit","river","custom"],ke=["glass","auto"],Ae=["today","7d"],Se=["auto","en","es"],Ee={preset:"rings",theme:"glass",period:"today",language:"auto",animations:!0},Ce={rings:[{type:"header",style:"full"},{type:"hero",style:"rings"},{type:"split_now",style:"bar"},{type:"loads",style:"bars"},{type:"figures",style:"row"},{type:"footer",style:"sentence"}],cockpit:[{type:"header",style:"full"},{type:"hero",style:"gauge"},{type:"figures",style:"tiles"},{type:"loads",style:"priorities"},{type:"timeline",style:"strip"},{type:"footer",style:"last_decision"}],river:[{type:"header",style:"full"},{type:"hero",style:"curve"},{type:"loads",style:"rings"},{type:"split_now",style:"flow"},{type:"figures",style:"inline"},{type:"footer",style:"sentence"}]},Me=new Set(["type","entry_id","title","preset","theme","period","language","animations","sections","view_layout","grid_options","layout_options","visibility"]),je={header:[],hero:["metric"],split_now:[],loads:["loads"],figures:["figures"],timeline:[],footer:[]};function ze(e){return"object"==typeof e&&null!==e&&!Array.isArray(e)}function Oe(e,t){const i=e.type,r={type:i,style:ye[i][0]};"string"==typeof e.style&&ye[i].includes(e.style)?r.style=e.style:void 0!==e.style&&t.push({code:"unknown_style",where:`${i}.style`}),!0===e.hidden&&(r.hidden=!0);for(const r of Object.keys(e))"type"!==r&&"style"!==r&&"hidden"!==r&&(je[i].includes(r)||t.push({code:"unknown_key",where:`${i}.${r}`}));if("hero"===i&&void 0!==e.metric&&(be.includes(e.metric)?r.metric=e.metric:t.push({code:"unknown_value",where:"hero.metric"})),"loads"===i&&void 0!==e.loads&&(Array.isArray(e.loads)?r.loads=e.loads.filter(e=>"string"==typeof e):t.push({code:"unknown_value",where:"loads.loads"})),"figures"===i&&void 0!==e.figures)if(Array.isArray(e.figures)){const i=[];for(const r of e.figures)xe.includes(r)?i.includes(r)||i.push(r):t.push({code:"unknown_value",where:`figures.${String(r)}`});r.figures=i}else t.push({code:"unknown_value",where:"figures.figures"});return r}function Pe(e){const t=ze(e)?e:{},i=[];for(const e of Object.keys(t))Me.has(e)||i.push({code:"unknown_key",where:e});for(const[e,r]of[["theme",ke],["period",Ae],["language",Se],["preset",$e]])void 0===t[e]||r.includes(t[e])||i.push({code:"unknown_value",where:e});const r=$e.includes(t.preset)?t.preset:Array.isArray(t.sections)?"custom":"rings";let s=[];if("custom"!==r)s=Ce[r].map(e=>({...e}));else if(Array.isArray(t.sections))for(const e of t.sections)ze(e)&&ve.includes(e.type)?s.some(t=>t.type===e.type)?i.push({code:"duplicate_section",where:String(e.type)}):s.push(Oe(e,i)):i.push({code:"unknown_section",where:ze(e)?String(e.type):String(e)});const o=s.find(e=>"hero"===e.type),a=s.find(e=>"timeline"===e.type);o&&a&&"curve"===o.style&&!o.hidden&&"curve"===a.style&&(a.style="strip",i.push({code:"curve_twice",where:"timeline.style"}));return{preset:r,sections:[...s,...ve.filter(e=>!s.some(t=>t.type===e)).map(e=>({type:e,style:ye[e][0],hidden:!0}))],warnings:i}}function Ne(e){return!e.hidden}function Ue(e){return e.figures||we[e.style]||we.row}function Te(e){const t={type:e.type,style:e.style};return e.hidden&&(t.hidden=!0),"hero"===e.type&&e.metric&&"day_score"!==e.metric&&(t.metric=e.metric),"loads"===e.type&&e.loads&&(t.loads=[...e.loads]),"figures"===e.type&&e.figures&&(t.figures=[...e.figures]),t}function Re(e,t,i){const r={...e};let s=t;return"custom"===s||function(e,t){const i=e=>JSON.stringify(e.filter(e=>!e.hidden).map(Te));return i(e)===i(t)}(i,Ce[s])||(s="custom"),delete r.sections,delete r.preset,s!==Ee.preset&&(r.preset=s),"custom"===s&&(r.sections=i.map(Te).filter(e=>!e.hidden||Object.keys(e).length>3||e.style!==ye[e.type][0])),r}const Fe=new Set(["unknown","unavailable","","none"]);function Be(e,t){const i={type:"solarsplit/day"};return t&&(i.entry_id=t),e.callWS(i)}function qe(e,t){if(!e||!t)return;const i=e.states[t];return i&&!Fe.has(i.state)?i:void 0}function He(e){if(null==e||""===e)return null;const t=Number(e);return Number.isFinite(t)?t:null}function Le(e,t){const i=qe(e,t);return i?He(i.state):null}function We(e){if("string"!=typeof e||!e)return null;const t=Date.parse(e);return Number.isFinite(t)?t:null}function De(e,t,i){return Math.min(Math.max(e,t),i)}function Ie(e){const t=e.filter(e=>"number"==typeof e&&Number.isFinite(e));return t.length?t.reduce((e,t)=>e+t,0)/t.length:null}const Ve={loading:"Loading SolarSplit…",error:"SolarSplit is not available",error_hint:"Check that the integration is set up and loaded.",render_error:"SolarSplit could not draw this card",nothing:"Every section is hidden. Add one in the editor.",title:"Surplus",shadow:"Shadow mode",header_line:"{budget} free · {assigned} assigned",header_assigned:"{assigned} assigned",metric_day_score:"Day score",metric_solar_use:"Solar use",metric_objectives_met:"Objectives met",metric_no_grid:"No grid",metric_objectives_short:"Objectives",metric_solar_use_short:"Solar use",no_data_yet:"No data yet",period_today:"today",period_7d:"7-day mean",vs_average:"{arrow} {points} pts vs 7-day mean",vs_average_one:"{arrow} 1 pt vs 7-day mean",same_as_average:"Same as the 7-day mean",today_value:"Today {value}",grid_from_now:"{power} from the grid now",grid_to_now:"{power} to the grid now",timeline_title:"Surplus today",now:"Now",legend_avoidable:"Avoidable spill",legend_exported:"Exported",legend_grid:"Grid",legend_limited:"Export limited",legend_curtailed:"Curtailed (estimated)",tip_curtailed:"Curtailed (est.)",tip_production:"Production",tip_from_grid:"From the grid",tip_to_grid:"To the grid",tip_none:"No data",chart_label:"Surplus of the day, every 15 minutes. Use the left and right arrow keys to read each time.",flow_sun:"Surplus",split_title:"Surplus now",split_free:"Free",split_none:"No surplus to share now",loads_title:"Loads",priority:"Priority {priority}",objective_hours:"{done} / {minimum} h",objective_urgency:"No urgency {value}",objective_request:"Request met {value}",objective_none_request:"No request",objective_met:"Met",objective_final:"final",objective_blocked:"blocked",solar_today:"{energy} kWh solar today",dot_running:"Running",dot_waiting:"Waiting",dot_blocked:"Blocked",dot_idle:"No request",dot_starting:"Starting",dot_off:"Off",figures_title:"Figures",figure_savings:"Savings",figure_avoidable_spill:"Avoidable spill",figure_grid_with_sun:"Grid with sun",figure_budget:"Budget now",figure_solar_used:"Solar used",figure_production:"Production",figure_curtailed:"Curtailed",detail_estimated:"estimated, today",detail_estimated_7d:"estimated, 7-day mean",export_chip:"Export limited · {reason}",export_reason_price:"Sell price",export_reason_manual:"Manual",export_reason_follow:"By the inverter",export_reason_releasing:"Being released",footer_export_limited:"Export limited ({reason}).",footer_export_limited_plain:"Export limited.",footer_curtailment:"The inverter holds back about {power}.",footer_measuring:"Export released for a moment to measure the real surplus.",detail_of_exported:"of {energy} kWh exported",detail_managed_loads:"taken by managed loads",detail_assigned:"{power} assigned",detail_of_produced:"of {energy} kWh produced",detail_now:"now",footer_paused:"Paused: the master switch is off and every load stays as it is.",footer_zero_injection:"Nothing is switched until the export is allowed again.",footer_no_solar:"No solar production: nothing to share until the sun is back.",footer_no_solar_fill:"No solar production. {load} runs from the grid to meet its minimum hours.",footer_unknown:"Waiting for the first data from SolarSplit.",footer_starting:"SolarSplit has just started: nothing is decided until its entities have a state.",footer_sharing:"Sharing {power} of surplus: {loads}.",footer_free:"{power} of surplus is free.",footer_no_surplus:"No surplus right now: the house uses everything the sun gives.",footer_waits:"{load} waits: {reason}.",footer_blocked:"{load} is blocked: {reason}.",footer_all_met:"Every objective of today is met.",footer_shadow:"Shadow mode: nothing is switched for real.",footer_last:"Last change {ago}: {load} ({action}).",load_power:"{load} {power}",last_decision:"Last decision",last_none:"No switch yet",last_line:"{action} · {load}",simulated:"simulated",ago_now:"just now",ago_minutes:"{minutes} min ago",ago_hours:"{hours} h ago",ago_days:"{days} d ago",ed_entry:"Integration",ed_only_entry:"(the only one)",ed_title:"Title",ed_preset:"Preset",ed_preset_rings:"Rings",ed_preset_cockpit:"Cockpit",ed_preset_river:"River",ed_preset_custom:"Custom",ed_sections:"Sections",ed_sections_hint:"Drag to reorder, or use the arrow keys on the handle.",ed_hidden:"Hidden sections",ed_add:"Add {name}",ed_move:"Move {name}",ed_hide:"Hide {name}",ed_expand:"Options of {name}",ed_collapse:"Close the options of {name}",ed_style:"Style",ed_metric:"Figure in the centre",ed_loads:"Loads",ed_loads_all:"All with something to show",ed_loads_none:"No loads found",ed_figures:"Figures",ed_count:"{count} of {total}",ed_appearance:"Appearance",ed_theme:"Theme",ed_theme_glass:"Glass (dark)",ed_theme_auto:"Home Assistant theme",ed_period:"Figures of",ed_period_today:"Today",ed_period_7d:"7-day mean",ed_language:"Language",ed_language_auto:"Automatic",ed_language_en:"English",ed_language_es:"Spanish",ed_animations:"Animations",ed_on:"On",ed_off:"Off",ed_warnings:"Ignored in the YAML",warn_unknown_key:"Unknown option: {where}",warn_unknown_section:"Unknown section: {where}",warn_duplicate_section:"Section listed twice: {where}",warn_unknown_style:"Unknown style: {where}",warn_unknown_value:"Unknown value: {where}",warn_curve_twice:"The curve is already the hero: the timeline uses the strip",section_header:"Header",section_hero:"Hero",section_split_now:"Surplus now",section_loads:"Loads",section_figures:"Figures",section_timeline:"Timeline",section_footer:"Footer",style_full:"Full",style_minimal:"Minimal",style_rings:"Rings",style_gauge:"Gauge",style_curve:"Curve",style_number:"Number",style_bar:"Bar",style_flow:"Flow",style_bars:"Bars",style_priorities:"Priorities",style_tiles:"Tiles",style_row:"Row",style_inline:"Inline",style_strip:"Strip",style_sentence:"Sentence",style_last_decision:"Last decision",card_description:"How well the surplus is used: day score, split now, loads and objectives.",reason_paused:"Paused",reason_settling:"Waiting for the last change to settle",reason_steady:"No change needed",reason_fits:"Fits in the surplus",reason_no_budget:"Not enough surplus",reason_waiting_higher:"Waiting for higher priority loads",reason_not_eligible:"Usage condition not met",reason_min_on_time:"Minimum on time",reason_min_off_time:"Minimum off time",reason_on_delay:"Switch-on delay",reason_off_delay:"Switch-off delay",reason_manual:"Changed manually",reason_unmanaged:"Not managed",reason_unavailable:"Unavailable",reason_global_condition:"Global condition off",reason_variable:"Regulated externally",reason_global_shutdown:"Global condition off: switching off",reason_grid_unknown:"Grid reading missing or frozen",reason_mode_unknown:"Export-limited entity unknown",reason_global_unknown:"Global condition unknown",reason_condition_unknown:"Usage condition unknown",reason_switched_off:"Switched off externally",reason_external:"Regulated by the device outside its automatic mode",reason_full_power:"Full power: nothing ahead of it",reason_limited:"Limited to what the self-regulating loads ahead leave",reason_target_reached:"Daily target reached",reason_waiting_request:"Waiting for a request",reason_out_of_season:"Out of season",reason_season_unknown:"Season unknown",reason_grid_fill:"Filling the minimum from the grid (cheapest hours)",reason_grid_fill_no_price:"Filling the minimum from the grid (no prices: last hours)",reason_grid_fill_urgent:"Urgent minimum from the grid",reason_safety_stop:"Stopped for safety",reason_run_request:"Asked to run now",reason_request_end:"Its request has ended",reason_opt_out:"The water heater's manager wants no sun for now",reason_hold:"Held on by request",reason_grid_limit:"Grid fill would exceed the contracted power",reason_no_solar:"No solar production: left as it is",reason_maintenance:"Maintenance: nothing is switched",reason_source_change:"Grid sensor changed: waiting for the smoothing window",reason_grid_feed:"Follows the real grid: nothing reserved ahead of it",reason_grid_feed_reserved:"Follows the virtual grid: surplus reserved for the loads ahead",reason_starting:"Starting: waiting for its input entities to have a state",state_on:"On",state_off:"Off",state_waiting:"Waiting",state_blocked:"Blocked",state_manual:"Manual",state_unmanaged:"Not managed",state_unavailable:"Unavailable",state_external:"External",state_starting:"Starting",mode_normal:"Normal",mode_zero_injection:"Export limited",mode_paused:"Paused",mode_no_solar:"No solar production",mode_starting:"Starting",action_none:"None",action_turn_on:"Switch on",action_turn_off:"Switch off"},Ge={loading:"Cargando SolarSplit…",error:"SolarSplit no está disponible",error_hint:"Comprueba que la integración está configurada y cargada.",render_error:"SolarSplit no ha podido dibujar esta tarjeta",nothing:"Todas las secciones están ocultas. Añade alguna en el editor.",title:"Excedentes",shadow:"Modo sombra",header_line:"{budget} libres · {assigned} asignados",header_assigned:"{assigned} asignados",metric_day_score:"Puntuación del día",metric_solar_use:"Aprovechamiento solar",metric_objectives_met:"Objetivos cumplidos",metric_no_grid:"Sin red",metric_objectives_short:"Objetivos",metric_solar_use_short:"Uso solar",no_data_yet:"Sin datos todavía",period_today:"hoy",period_7d:"media de 7 días",vs_average:"{arrow} {points} puntos frente a la media de 7 días",vs_average_one:"{arrow} 1 punto frente a la media de 7 días",same_as_average:"Igual que la media de 7 días",today_value:"Hoy {value}",grid_from_now:"{power} de la red ahora",grid_to_now:"{power} a la red ahora",timeline_title:"Excedente de hoy",now:"Ahora",legend_avoidable:"Vertido evitable",legend_exported:"Vertido",legend_grid:"Red",legend_limited:"Exportación limitada",legend_curtailed:"Recortado (estimado)",tip_curtailed:"Recortado (est.)",tip_production:"Producción",tip_from_grid:"De la red",tip_to_grid:"A la red",tip_none:"Sin datos",chart_label:"Excedente del día, cada 15 minutos. Usa las flechas izquierda y derecha para leer cada hora.",flow_sun:"Excedente",split_title:"Excedente ahora",split_free:"Libre",split_none:"Ahora no hay excedente que repartir",loads_title:"Cargas",priority:"Prioridad {priority}",objective_hours:"{done} / {minimum} h",objective_urgency:"Sin urgencia {value}",objective_request:"Petición atendida {value}",objective_none_request:"Sin petición",objective_met:"Cumplido",objective_final:"final",objective_blocked:"bloqueada",solar_today:"{energy} kWh solares hoy",dot_running:"En marcha",dot_waiting:"Esperando",dot_blocked:"Bloqueada",dot_idle:"Sin petición",dot_starting:"Arrancando",dot_off:"Apagada",figures_title:"Cifras",figure_savings:"Ahorro",figure_avoidable_spill:"Vertido evitable",figure_grid_with_sun:"Red con sol",figure_budget:"Presupuesto ahora",figure_solar_used:"Solar aprovechada",figure_production:"Producción",figure_curtailed:"Recortado",detail_estimated:"estimado, hoy",detail_estimated_7d:"estimado, media de 7 días",export_chip:"Exportación limitada · {reason}",export_reason_price:"Precio de venta",export_reason_manual:"Manual",export_reason_follow:"Por el inversor",export_reason_releasing:"Liberándose",footer_export_limited:"Exportación limitada ({reason}).",footer_export_limited_plain:"Exportación limitada.",footer_curtailment:"El inversor recorta unos {power}.",footer_measuring:"Exportación liberada un momento para medir el excedente real.",detail_of_exported:"de {energy} kWh vertidos",detail_managed_loads:"de las cargas gestionadas",detail_assigned:"{power} asignados",detail_of_produced:"de {energy} kWh producidos",detail_now:"ahora",footer_paused:"En pausa: el interruptor general está apagado y cada carga se queda como está.",footer_zero_injection:"No se cambia nada hasta que se pueda verter de nuevo.",footer_no_solar:"Sin producción solar: no hay nada que repartir hasta que vuelva el sol.",footer_no_solar_fill:"Sin producción solar. {load} funciona con red para completar sus horas mínimas.",footer_unknown:"Esperando los primeros datos de SolarSplit.",footer_starting:"SolarSplit acaba de arrancar: no se decide nada hasta que sus entidades tengan estado.",footer_sharing:"Repartiendo {power} de excedente: {loads}.",footer_free:"Hay {power} de excedente libre.",footer_no_surplus:"Ahora no hay excedente: la casa consume todo lo que da el sol.",footer_waits:"{load} espera: {reason}.",footer_blocked:"{load} está bloqueada: {reason}.",footer_all_met:"Todos los objetivos de hoy están cumplidos.",footer_shadow:"Modo sombra: no se enciende ni se apaga nada de verdad.",footer_last:"Último cambio {ago}: {load} ({action}).",load_power:"{load} {power}",last_decision:"Última decisión",last_none:"Todavía ningún cambio",last_line:"{action} · {load}",simulated:"simulada",ago_now:"ahora mismo",ago_minutes:"hace {minutes} min",ago_hours:"hace {hours} h",ago_days:"hace {days} d",ed_entry:"Integración",ed_only_entry:"(la única)",ed_title:"Título",ed_preset:"Preset",ed_preset_rings:"Anillos",ed_preset_cockpit:"Cabina",ed_preset_river:"Río",ed_preset_custom:"Personalizado",ed_sections:"Secciones",ed_sections_hint:"Arrastra para ordenar, o usa las flechas del teclado sobre el asa.",ed_hidden:"Secciones ocultas",ed_add:"Añadir {name}",ed_move:"Mover {name}",ed_hide:"Ocultar {name}",ed_expand:"Opciones de {name}",ed_collapse:"Cerrar las opciones de {name}",ed_style:"Estilo",ed_metric:"Cifra central",ed_loads:"Cargas",ed_loads_all:"Todas las que tengan algo que mostrar",ed_loads_none:"No se han encontrado cargas",ed_figures:"Cifras",ed_count:"{count} de {total}",ed_appearance:"Apariencia",ed_theme:"Tema",ed_theme_glass:"Cristal (oscuro)",ed_theme_auto:"Tema de Home Assistant",ed_period:"Cifras de",ed_period_today:"Hoy",ed_period_7d:"Media de 7 días",ed_language:"Idioma",ed_language_auto:"Automático",ed_language_en:"Inglés",ed_language_es:"Español",ed_animations:"Animaciones",ed_on:"Sí",ed_off:"No",ed_warnings:"Ignorado en el YAML",warn_unknown_key:"Opción desconocida: {where}",warn_unknown_section:"Sección desconocida: {where}",warn_duplicate_section:"Sección repetida: {where}",warn_unknown_style:"Estilo desconocido: {where}",warn_unknown_value:"Valor desconocido: {where}",warn_curve_twice:"La curva ya es el hero: la línea de tiempo usa la franja",section_header:"Cabecera",section_hero:"Hero",section_split_now:"Excedente ahora",section_loads:"Cargas",section_figures:"Cifras",section_timeline:"Línea de tiempo",section_footer:"Pie",style_full:"Completa",style_minimal:"Mínima",style_rings:"Anillos",style_gauge:"Medidor",style_curve:"Curva",style_number:"Número",style_bar:"Barra",style_flow:"Flujo",style_bars:"Barras",style_priorities:"Prioridades",style_tiles:"Baldosas",style_row:"Fila",style_inline:"En línea",style_strip:"Franja",style_sentence:"Frase",style_last_decision:"Última decisión",card_description:"Cómo se aprovecha el excedente: puntuación del día, reparto ahora, cargas y objetivos.",reason_paused:"En pausa",reason_settling:"Esperando a que se asiente el último cambio",reason_steady:"Sin cambios",reason_fits:"Cabe en el excedente",reason_no_budget:"Excedente insuficiente",reason_waiting_higher:"Esperando a cargas de más prioridad",reason_not_eligible:"Condición de uso no cumplida",reason_min_on_time:"Tiempo mínimo encendida",reason_min_off_time:"Tiempo mínimo apagada",reason_on_delay:"Retardo de encendido",reason_off_delay:"Retardo de apagado",reason_manual:"Cambiada a mano",reason_unmanaged:"No gestionada",reason_unavailable:"No disponible",reason_global_condition:"Condición global apagada",reason_variable:"Regulada externamente",reason_global_shutdown:"Condición global apagada: se apaga",reason_grid_unknown:"Lectura de red ausente o congelada",reason_mode_unknown:"Entidad de exportación limitada desconocida",reason_global_unknown:"Condición global desconocida",reason_condition_unknown:"Condición de uso desconocida",reason_switched_off:"Apagada desde fuera",reason_external:"Regulada por el dispositivo fuera de su modo automático",reason_full_power:"Potencia máxima: nada por delante",reason_limited:"Limitada a lo que dejan las cargas anteriores que se regulan solas",reason_target_reached:"Objetivo diario cumplido",reason_waiting_request:"Esperando una petición",reason_out_of_season:"Fuera de temporada",reason_season_unknown:"Temporada desconocida",reason_grid_fill:"Completando el mínimo con red (horas más baratas)",reason_grid_fill_no_price:"Completando el mínimo con red (sin precios: últimas horas)",reason_grid_fill_urgent:"Mínimo urgente con red",reason_safety_stop:"Parada por seguridad",reason_run_request:"Marcha pedida",reason_request_end:"Su petición ha terminado",reason_opt_out:"Quien gestiona el termo no quiere sol por ahora",reason_hold:"Retenida encendida por petición",reason_grid_limit:"El llenado con red superaría la potencia contratada",reason_no_solar:"Sin producción solar: se deja como está",reason_maintenance:"Mantenimiento: no se enciende ni se apaga nada",reason_source_change:"Cambio de sensor de red: esperando la ventana de suavizado",reason_grid_feed:"Sigue la red real: nada reservado por delante",reason_grid_feed_reserved:"Sigue la red virtual: excedente reservado para las cargas de delante",reason_starting:"Arrancando: esperando a que sus entidades de entrada tengan estado",state_on:"Encendida",state_off:"Apagada",state_waiting:"Esperando",state_blocked:"Bloqueada",state_manual:"Manual",state_unmanaged:"No gestionada",state_unavailable:"No disponible",state_external:"Externa",state_starting:"Arrancando",mode_normal:"Normal",mode_zero_injection:"Exportación limitada",mode_paused:"En pausa",mode_no_solar:"Sin sol",mode_starting:"Arrancando",action_none:"Ninguna",action_turn_on:"Encender",action_turn_off:"Apagar"};function Xe(e){const t=(e||"").toLowerCase();return t.startsWith("es")||t.startsWith("en")}function Ye(e){return e.toLowerCase().startsWith("es")}function Ze(e){return e&&(e.locale&&e.locale.language||e.language)||void 0}function Ke(e,t){if("es"===t||"en"===t)return t;const i=Ze(e);if(Xe(i))return i;const r=e&&e.config?e.config.language:void 0;return Xe(r)?r:"en"}function Je(e,t,i={}){let r=(Ye(e)?Ge:Ve)[t]||Ve[t]||t;for(const e of Object.keys(i))r=r.split(`{${e}}`).join(String(i[e]));return r}function Qe(e){return Object.prototype.hasOwnProperty.call(Ve,e)}function et(e,t,i){if(!i)return"—";const r=`${t}_${i}`;return Qe(r)?Je(e,r):i}function tt(e,t,i=0){if(null==t||!Number.isFinite(t))return"—";const[r,s]=Math.abs(t).toFixed(i).split("."),o=Ye(e),a=r.length>(o?4:3)?r.replace(/\B(?=(\d{3})+(?!\d))/g,o?".":","):r;return(t<0&&0!==Number(Math.abs(t).toFixed(i))?"−":"")+a+(s?(o?",":".")+s:"")}function it(e,t){return null!=t&&Number.isFinite(t)?Math.abs(t)>=1e4?`${tt(e,t/1e3,1)} kW`:`${tt(e,Math.round(t))} W`:"—"}function rt(e,t){return null!=t&&Number.isFinite(t)?`${tt(e,Math.round(t))} %`:"—"}function st(e,t){const i=e&&e.locale?e.locale.time_format:void 0;if("12"===i)return!0;if("24"===i)return!1;try{const e="system"===i?void 0:t,r=new Intl.DateTimeFormat(e,{hour:"numeric"}).resolvedOptions();if("boolean"==typeof r.hour12)return r.hour12}catch(e){}return!Ye(t)}function ot(e,t,i){const r=Math.max(0,Math.floor((i-t)/6e4));if(r<1)return Je(e,"ago_now");if(r<60)return Je(e,"ago_minutes",{minutes:r});const s=Math.floor(r/60);return s<48?Je(e,"ago_hours",{hours:s}):Je(e,"ago_days",{days:Math.floor(s/24)})}const at=30;function nt(e,t){const i=e.reduce((e,t)=>e+t.seconds,0);return i<=0?0:e.reduce((e,i)=>e+t(i)*i.seconds,0)/i}function lt(e){const t=[];return e.buckets.forEach((i,r)=>{const s=function(e,t){if(!t.known)return[];const i=e.loads.filter(e=>t.loads[e]>=at).map(e=>`load:${e}`);return t.avoidable>=at&&i.push("avoidable"),t.import>=at&&i.push("grid"),i}(e,i),o=t[t.length-1];o&&o.kinds.join()===s.join()?o.count+=1:t.push({kinds:s,first:r,count:1})}),t}function dt(e){const t=[];return e.buckets.forEach((e,i)=>{if(!e.limited)return;const r=t[t.length-1];r&&r.first+r.count===i?r.count+=1:t.push({first:i,count:1})}),t}const ct=new Set(["on","off","waiting","blocked","starting"]);function ut(e,t){return null===e||null===t||e+t<=0?null:100*(1-t/(e+t))}function pt(e,t,i){const r=t.entities||{},s=t=>qe(e,r[t]),o=e.states[r.day_score]&&e.states[r.day_score].attributes.history||[],a="7d"===i,n=t=>{const i=e.states[r[t]],s=Le(e,r[t]),o=i?He(i.attributes.average_7d):null;return{value:a?o:s,today:s,average:o,entity:r[t]}},l=(t,i,s,n=(t=>Boolean(r[t]&&e.states[r[t]]))(t))=>({value:a?Ie(o.map(e=>He(e[i]))):s,available:n,entity:r[t]}),d=s("solar_used_today"),c=s("avoidable_spill_today"),u=Le(e,r.solar_used_today),p=Le(e,r.grid_with_sun_today),h=d?He(d.attributes.production):null,g=ut(u,p),_=Ie(o.map(e=>ut(He(e.solar_used),He(e.grid_with_sun)))),f=e.states[r.savings_today],m=e.states[r.objectives_met]&&e.states[r.objectives_met].attributes.loads||d&&d.attributes.loads||{},v=(t.managed_loads||[]).map(t=>{const i=qe(e,t.entities.load_state),r=qe(e,t.entities.load_reason),s=qe(e,t.entities.objective_pending),o=m[t.name]||{},a=o.objective,n=a?{type:a.type,value:He(a.value),counted:!0===a.counted,excluded:a.excluded||null,blocked:!0===a.blocked,final:!0===a.final,done:s?He(s.attributes.done):null,minimum:s?He(s.attributes.minimum):null}:null,l=i?He(i.attributes.power):null,d=i?i.state:null;return{id:t.id,name:t.name,state:d,reason:r?r.state:null,power:l,priority:i?He(i.attributes.effective_priority):null,objective:n,solar:He(o.solar_kwh),entity:t.entities.load_state,managed:null!==d&&ct.has(d),running:("on"===d||"waiting"===d)&&null!==l&&l>0,tone:"c3"}});v.sort((e,t)=>(null===e.priority?999:e.priority)-(null===t.priority?999:t.priority)),v.forEach((e,t)=>e.tone=`c${Math.min(t,3)}`);const y=e.states[r.last_decision],b=y?y.attributes:{},x=b.last_action?{action:String(b.last_action),load:b.last_load||null,reason:b.last_reason||null,time:We(b.last_time),shadow:!0===b.last_shadow}:null,w=Le(e,r.budget),$=Le(e,r.assigned_power),k=s("mode"),A=s("budget"),S=s("export_limited"),E=s("export_reason"),C=A?He(A.attributes.grid_import):null,M=A?He(A.attributes.grid_export):null;return{period:i,mode:k?k.state:null,shadow:!0===b.shadow,budget:w,assigned:$,free:null===w?null:Math.max(w-($||0),0),grid:null===C&&null===M?null:(C||0)-(M||0),metrics:{day_score:n("day_score"),solar_use:n("solar_use"),objectives_met:n("objectives_met"),no_grid:{value:a?_:g,today:g,average:_,entity:r.grid_with_sun_today}},solarUsed:l("solar_used_today","solar_used",u),avoidableSpill:l("avoidable_spill_today","spill_avoidable",Le(e,r.avoidable_spill_today)),gridWithSun:l("grid_with_sun_today","grid_with_sun",p),production:l("solar_used_today","production",h,null!==h||o.some(e=>null!==He(e.production))),savings:l("savings_today","savings",Le(e,r.savings_today)),curtailed:l("curtailed_today","curtailed",Le(e,r.curtailed_today)),exportLimited:Boolean(S&&"on"===S.state),exportReason:E&&"none"!==E.state?E.state:null,curtailment:Le(e,r.curtailment),measuring:Boolean(S&&"measuring"===S.attributes.phase),exportEntity:r.export_limited,spillTotal:a?Ie(o.map(e=>He(e.spill_total))):c?He(c.attributes.spill_total):null,currency:f&&f.attributes.unit_of_measurement||e.config&&e.config.currency||"",loads:v,last:x,lastEntity:r.last_decision,budgetEntity:r.budget,modeEntity:r.mode}}function ht(e){return!!e.managed&&(null!==e.objective||e.running||null!==e.solar&&e.solar>0)}function gt(e,t,i=!1){return t?e.loads.filter(e=>t.includes(e.id)||t.includes(e.name)):e.loads.filter(i?e=>e.managed:ht)}const _t=1e3,ft=300;function mt(e){return e.toFixed(1)}function vt(e,t){let i=`${t?"M":"L"}${mt(e[0][0])} ${mt(e[0][1])}`;for(let t=1;t<e.length;t+=1){const[r,s]=e[t-1],[o,a]=e[t],n=mt((r+o)/2);i+=`C${n} ${mt(s)} ${n} ${mt(a)} ${mt(o)} ${mt(a)}`}return i}function yt(e,t){return`${vt(e,!0)}${vt(t.slice().reverse(),!1)}Z`}function bt(e,t){const i=e.model.loads.find(e=>e.id===t);return i?i.tone:"c3"}function xt(e,t,i){const r=e.model.loads.find(e=>e.id===i);return r?r.name:t.names[i]||i}function wt(e,t){return De((t-e.from)/(e.to-e.from)*100,0,100)}function $t(e,t){const i=[];for(let e=Math.ceil(t.from/60);60*e<=t.to;e+=1)e%3==0&&i.push(e);return Z`<div class="hours" aria-hidden="true">
    ${i.map(i=>{const r=wt(t,60*i);return Z`<span class=${r<4?"first":r>96?"last":""} style="left:${r.toFixed(2)}%">${function(e,t){const i=t%24;return e?`${i%12||12} ${i<12?"AM":"PM"}`:String(i).padStart(2,"0")}(e.hour12,i)}</span>`})}
  </div>`}function kt(e,t,i){const r=e.probe&&e.probe.key===i?e.probe:null,s=r?t.buckets[r.index]:void 0,o=r?(r.index+.5)/t.buckets.length*100:0;return Z`${null===t.now?Q:Z`<div
          class="now ${wt(t,t.now)>86?"flip":""}"
          style="left:${wt(t,t.now).toFixed(2)}%"
          data-now
        >
          <span>${Je(e.lang,"now")}</span>
        </div>`}
    ${s?Z`<div class="cursor" style="left:${o.toFixed(2)}%"></div>`:Q}
    <div
      class="tip ${s?"shown":""} ${o>50?"left":""}"
      style="left:${o.toFixed(2)}%"
      role="status"
      aria-live="polite"
      data-tip
    >
      ${s?Z`<b>${function(e,t){const i=Math.floor(t/60)%24,r=String(Math.floor(t%60)).padStart(2,"0");return e?`${i%12||12}:${r} ${i<12?"AM":"PM"}`:`${String(i).padStart(2,"0")}:${r}`}(e.hour12,s.start)}</b>
            ${function(e,t,i){const{lang:r}=e;if(!i.known)return[{tone:"",name:Je(r,"tip_none"),value:""}];const s=[{tone:"sunline",name:Je(r,"tip_production"),value:it(r,i.production)},i.export>i.import?{tone:"",name:Je(r,"tip_to_grid"),value:it(r,i.export)}:{tone:"gridc",name:Je(r,"tip_from_grid"),value:it(r,i.import)}];for(const o of t.loads)i.loads[o]>=1&&s.push({tone:bt(e,o),name:xt(e,t,o),value:it(r,i.loads[o])});return i.avoidable>=1&&s.push({tone:"hatch",name:Je(r,"legend_avoidable"),value:it(r,i.avoidable)}),i.limited&&s.push({tone:"limited",name:Je(r,i.curtailed>=1?"tip_curtailed":"legend_limited"),value:i.curtailed>=1?it(r,i.curtailed):""}),s}(e,t,s).map(e=>Z`<div class="trow">
                  <i class=${e.tone}></i> <span>${e.name}</span> <span class="w">${e.value}</span>
                </div>`)}`:Q}
    </div>`}function At(e,t,i){const r=t.buckets.length,s=()=>e.probe&&e.probe.key===i?e.probe.index:-1,o=()=>{const e=function(e,t){return null===t||t<e.from||t>e.to?-1:Math.min(Math.floor((t-e.from)/15),e.buckets.length-1)}(t,t.now);if(e>=0)return e;for(let e=r-1;e>=0;e-=1)if(t.buckets[e].known)return e;return 0};return{pointer:t=>{const s=t.currentTarget.getBoundingClientRect();if(!s.width)return;const o=De(Math.floor((t.clientX-s.left)/s.width*r),0,r-1);e.setProbe({key:i,index:o})},leave:()=>e.setProbe(null),focus:()=>{s()<0&&e.setProbe({key:i,index:o()})},keydown:t=>{const a=s()<0?o():s();let n=a;if("ArrowLeft"===t.key)n=a-1;else if("ArrowRight"===t.key)n=a+1;else if("Home"===t.key)n=0;else{if("End"!==t.key)return"Escape"===t.key?void e.setProbe(null):void 0;n=r-1}t.preventDefault(),e.setProbe({key:i,index:De(n,0,r-1)})}}}function St(e,t,i,r,s){const o=At(e,t,i);return Z`<div class="chart">
    <div
      class="plot ${r}"
      role="group"
      tabindex="0"
      aria-label=${Je(e.lang,"chart_label")}
      data-plot=${i}
      @pointerdown=${o.pointer}
      @pointermove=${o.pointer}
      @pointerleave=${o.leave}
      @focus=${o.focus}
      @blur=${o.leave}
      @keydown=${o.keydown}
    >
      ${s} ${kt(e,t,i)}
    </div>
    ${$t(e,t)}
  </div>`}function Et(e,t,i){const{lang:r}=e,s=t.loads.map(i=>[bt(e,i),xt(e,t,i)]);return t.avoidable&&s.push(["hatch",Je(r,"legend_avoidable")]),i&&t.exported&&s.push(["spill",Je(r,"legend_exported")]),t.grid&&s.push(["gridc",Je(r,"legend_grid")]),t.limited&&s.push(["limited",Je(r,"legend_limited")]),i&&t.curtailed&&s.push(["curtail",Je(r,"legend_curtailed")]),s.length?Z`<div class="keys chart-keys">
    ${s.map(([e,t])=>Z`<div class="key" data-key=${t}><span class="dot sq ${e}"></span><span class="ellipsis">${t}</span></div>`)}
  </div>`:Q}function Ct(e,t,i,r){const s=t.buckets.length,o=t.grid?240:294,a=(o-14)/Math.max(t.peak,300),n=ft-o-4,l=null===t.now?null:wt(t,t.now)/100*_t,d=t.loads,c=[],u=[],p=[],h=dt(t).map(e=>{const t=e.first/s*_t;let i=(e.first+e.count)/s*_t;return null!==l&&l<i&&(i=Math.max(l,t+2)),K`<rect class="limit-band" x=${mt(t)} y="0" width=${mt(i-t)} height=${mt(o)}></rect>`});let g=0;for(;g<s;){if(!t.buckets[g].known){g+=1;continue}let r=g;for(;r+1<s&&t.buckets[r+1].known;)r+=1;const h=t.buckets.slice(g,r+1),_=e=>(g+e+.5)/s*_t,f=g/s*_t;let m=(r+1)/s*_t;null!==l&&l<m&&(m=Math.max(l,_(h.length-1)));const v=[f,...h.map((e,t)=>_(t)),m],y=[h[0],...h,h[h.length-1]],b=e=>y.map((t,i)=>[v[i],o-e(t)*a]),x=e=>t=>d.slice(0,e).reduce((e,i)=>e+(t.taken[i]||0),0),w=x(d.length);let $=b(()=>0);d.forEach((t,i)=>{const r=b(x(i+1));c.push(K`<path class="area ${bt(e,t)}" d=${yt(r,$)}></path>`),$=r});const k=b(e=>w(e)+e.avoidable),A=b(e=>Math.max(e.surplus,w(e)+e.avoidable));if(t.exported&&c.push(K`<path class="area spill" d=${yt(A,k)}></path>`),t.avoidable&&c.push(K`<path class="area avoid" d=${yt(k,$)}></path>
        <path d=${yt(k,$)} fill="url(#ss-hatch-${i})"></path>`),t.curtailed){const e=b(e=>Math.max(e.surplus,w(e)+e.avoidable)+e.curtailed);c.push(K`<path class="area curtail" d=${yt(e,A)}></path>`);const t=y.map(e=>e.curtailed>=1),i=t.indexOf(!0);i>=0&&p.push(vt(e.slice(Math.max(i-1,0),t.lastIndexOf(!0)+2),!0))}if(t.grid){const e=b(()=>0).map(([e],t)=>[e,o+Math.min(y[t].import*a,n)]);c.push(K`<path class="area gridc" d=${yt(b(()=>0),e)}></path>`)}const S=A.map(([,e])=>e<o-.5),E=S.indexOf(!0);E>=0&&u.push(vt(A.slice(Math.max(E-1,0),S.lastIndexOf(!0)+2),!0)),g=r+1}return St(e,t,i,`curve ${r}`,Z`<svg viewBox="0 0 ${_t} ${ft}" preserveAspectRatio="none" aria-hidden="true">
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
      ${h} ${c}
      <path class="axis" d="M0 ${mt(o)}H${_t}"></path>
      ${p.map(e=>K`<path class="curtail-line" d=${e}></path>`)}
      ${u.map(e=>K`<path class="surplus" d=${e}></path>`)}
    </svg>`)}function Mt(e){"Enter"!==e.key&&" "!==e.key||(e.preventDefault(),e.currentTarget.click())}function jt(e,t,i,r,s){return t?Z`<div
    class=${i}
    role="button"
    tabindex="0"
    aria-label=${r}
    @click=${()=>e.open(t)}
    @keydown=${Mt}
  >
    ${s}
  </div>`:Z`<div class=${i}>${s}</div>`}const zt=Z`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round">
    <circle cx="12" cy="9" r="3.6" fill="currentColor" stroke="none"></circle>
    <path d="M12 2.2v1.6M5.6 4.6l1.1 1.1M18.4 4.6l-1.1 1.1M3.2 10h1.6M19.2 10h1.6"></path>
    <path d="M12 15v6.3M12 15c0 2.6-2 3.7-5 3.7V21.3M12 15c0 2.6 2 3.7 5 3.7V21.3" stroke-linejoin="round"></path>
  </svg>`,Ot=Z`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round">
    <circle cx="12" cy="12" r="9"></circle>
    <path d="M12 11v5.5M12 7.6v.1"></path>
  </svg>`,Pt=Z`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round">
    <circle cx="12" cy="12" r="4.2" fill="currentColor" stroke="none"></circle>
    <path d="M12 2.5v2.2M12 19.300v2.2M2.5 12h2.2M19.3 12h2.2M5.3 5.300l1.5 1.500M17.2 17.200l1.5 1.500M5.3 18.700l1.5-1.500M17.2 6.800l1.5-1.5"></path>
  </svg>`,Nt=Z`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
    <path d="M4 12h15M13.5 6.500L19 12l-5.5 5.5"></path>
  </svg>`,Ut=Z`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round">
    <circle cx="12" cy="12" r="9"></circle>
    <path d="M12 7v5l3.2 2"></path>
  </svg>`;function Tt(e){return"normal"===e.mode?"ok":"no_solar"===e.mode||null===e.mode?"":"sun"}function Rt(e){const{model:t,lang:i}=e,r=et(i,"mode",t.mode);return t.shadow?`${r} · ${Je(i,"shadow")}`:r}function Ft(e){const{model:t,lang:i}=e,r=`export_reason_${t.exportReason}`;return t.exportReason&&Qe(r)?Je(i,r):""}const Bt={day_score:"metric_day_score",solar_use:"metric_solar_use",objectives_met:"metric_objectives_met",no_grid:"metric_no_grid"},qt=[["solar_use","sun"],["objectives_met","blue"],["no_grid","ok"]];function Ht(e){return e.metric||"day_score"}function Lt(e,t){const{model:i,lang:r}=e,s=i.metrics[t].value,o="7d"===i.period?`${Je(r,Bt[t])} · ${Je(r,"period_7d")}`:Je(r,Bt[t]);return null===s?Z`<div class="big none">—</div>
      <div class="caption">${Je(r,"no_data_yet")}</div>`:Z`<div class="big">${tt(r,Math.round(s))}<small>%</small></div>
    <div class="caption">${o}</div>`}function Wt(e,t){const{model:i,lang:r}=e,{today:s,average:o}=i.metrics[t];if("7d"===i.period)return null===s?Q:Z`<div class="compare">${Je(r,"today_value",{value:rt(r,s)})}</div>`;if(null===s||null===o)return Q;const a=Math.round(s-o);return 0===a?Z`<div class="compare">${Je(r,"same_as_average")}</div>`:Z`<div class="compare ${a>0?"up":"down"}">
    ${Je(r,1===Math.abs(a)?"vs_average_one":"vs_average",{arrow:a>0?"▲":"▼",points:tt(r,Math.abs(a))})}
  </div>`}const Dt="M43.43 156.57 A80 80 0 1 1 156.57 156.57";function It(e,t){return e.pulsing.has(t.id)?"pulse":""}function Vt(e,t){const{lang:i}=e,r=t.objective;if(!r)return"waiting_request"===t.reason?Z`<div class="goal muted">${Je(i,"objective_none_request")}</div>`:null!==t.solar&&t.solar>0?Z`<div class="goal muted">${tt(i,t.solar,1)} kWh</div>`:Z`<div class="goal muted">—</div>`;const s=null!==r.value&&r.value>=99.95;let o;o="hours"===r.type?null===r.done||null===r.minimum?rt(i,r.value):Je(i,"objective_hours",{done:tt(i,Math.min(r.done,99),1),minimum:tt(i,r.minimum,r.minimum%1?1:0)}):null===r.value?"request"===r.type?Je(i,"objective_none_request"):"—":Je(i,"urgency"===r.type?"objective_urgency":"objective_request",{value:rt(i,r.value)});const a=r.blocked?Z`<em class="bad">${Je(i,"objective_blocked")}</em>`:r.final?Z`<em>${Je(i,"objective_final")}</em>`:Q;return Z`<div class="goal ${s?"met":null===r.value?"muted":""}">${o}${a}</div>`}function Gt(e){return null===e.priority?"·":String(e.priority)}function Xt(e,t){return Ue(t).map(t=>function(e,t){const{model:i,lang:r}=e,s=Je(r,"7d"===i.period?"period_7d":"period_today"),o=Je(r,`figure_${t}`),a=e=>tt(r,e,null!==e&&e>=100?0:2);switch(t){case"savings":return i.savings.available?{key:t,name:o,value:tt(r,i.savings.value,2),unit:i.currency,detail:s,tone:"ok",entity:i.savings.entity}:null;case"avoidable_spill":return i.avoidableSpill.available?{key:t,name:o,value:a(i.avoidableSpill.value),unit:"kWh",detail:null===i.spillTotal?s:Je(r,"detail_of_exported",{energy:tt(r,i.spillTotal,1)}),tone:"sun",entity:i.avoidableSpill.entity}:null;case"grid_with_sun":return i.gridWithSun.available?{key:t,name:o,value:a(i.gridWithSun.value),unit:"kWh",detail:Je(r,"detail_managed_loads"),tone:"grid",entity:i.gridWithSun.entity}:null;case"budget":return i.budgetEntity?{key:t,name:o,value:tt(r,null===i.budget?null:Math.round(i.budget)),unit:"W",detail:null===i.assigned?Je(r,"detail_now"):Je(r,"detail_assigned",{power:it(r,i.assigned)}),tone:"",entity:i.budgetEntity}:null;case"solar_used":return i.solarUsed.available?{key:t,name:o,value:a(i.solarUsed.value),unit:"kWh",detail:null===i.production.value?s:Je(r,"detail_of_produced",{energy:tt(r,i.production.value,1)}),tone:"",entity:i.solarUsed.entity}:null;case"curtailed":return i.curtailed.available?{key:t,name:o,value:a(i.curtailed.value),unit:"kWh",detail:Je(r,"7d"===i.period?"detail_estimated_7d":"detail_estimated"),tone:"bad",entity:i.curtailed.entity}:null;case"production":return i.production.available?{key:t,name:o,value:a(i.production.value),unit:"kWh",detail:s,tone:"",entity:i.production.entity}:null;default:return null}}(e,t)).filter(e=>null!==e)}function Yt(e,t){const{line:i,lang:r}=e;return i?Z`<div class="timeline timeline-${t}">
    <div class="cap"><span>${Je(r,"timeline_title")}</span></div>
    ${"curve"===t?Ct(e,i,"timeline","small"):function(e,t,i){const r=t.buckets.length,s=null===t.now?100:wt(t,t.now);return St(e,t,i,"strip",Z`<div class="strip-bar" aria-hidden="true">
      ${lt(t).map(i=>{if(!i.kinds.length)return Q;const o=i.first/r*100,a=Math.min((i.first+i.count)/r*100,Math.max(s,o+.4))-o,n=100/i.kinds.length;return i.kinds.map((i,r)=>{const s=0===i.indexOf("load:")?i.slice(5):null,l=s?bt(e,s):"avoidable"===i?"hatch":"gridc";return Z`<i
            class=${l}
            data-run=${s?xt(e,t,s):i}
            style="left:${o.toFixed(2)}%;width:${a.toFixed(2)}%;top:${(n*r).toFixed(2)}%;height:${n.toFixed(2)}%"
          ></i>`})})}
      ${dt(t).map(e=>{const t=e.first/r*100,i=Math.min((e.first+e.count)/r*100,Math.max(s,t+.4))-t;return Z`<i class="limit-band" data-limited style="left:${t.toFixed(2)}%;width:${i.toFixed(2)}%;top:0;height:100%"></i>`})}
    </div>`)}(e,i,"timeline")}
    ${Et(e,i,"curve"===t)}
  </div>`:Q}const Zt=new Set(["on_delay","min_off_time","settling","waiting_higher","no_budget","source_change","fits"]);function Kt(e){return e.charAt(0).toLowerCase()+e.slice(1)}const Jt={header:{full:e=>{const{model:t,lang:i}=e,r=null===t.assigned&&null===t.free?"":null===t.free?Je(i,"header_assigned",{assigned:it(i,t.assigned)}):Je(i,"header_line",{budget:it(i,t.free),assigned:it(i,t.assigned)});return Z`<div class="header full">
    <div class="mark">${zt}</div>
    ${jt(e,t.budgetEntity,"head",e.title,Z`<div class="title ellipsis">${e.title}</div>
        ${r?Z`<div class="sub ellipsis">${r}</div>`:Q}`)}
    ${function(e){const{model:t,lang:i}=e;if(!t.exportLimited||"zero_injection"!==t.mode)return null;const r=Ft(e);let s=r?Je(i,"export_chip",{reason:r}):Je(i,"mode_zero_injection");return t.shadow&&(s=`${s} · ${Je(i,"shadow")}`),jt(e,t.exportEntity||t.modeEntity,"pill sun limit",s,Z`<span data-export-chip>${s}</span>`)}(e)||jt(e,t.modeEntity,`pill ${Tt(t)}`,Rt(e),Z`${Rt(e)}`)}
  </div>`},minimal:e=>Z`<div class="header minimal">
    <div class="title ellipsis">${e.title}</div>
    ${jt(e,e.model.modeEntity,"status",Rt(e),Z`<span class="dot ${Tt(e.model)}"></span><span>${Rt(e)}</span>`)}
  </div>`},hero:{rings:(e,t)=>{const{model:i,lang:r}=e,s=Ht(t),o=[88,72,56];return Z`<div class="hero hero-rings" data-metric=${s}>
    ${jt(e,i.metrics[s].entity,"dial",Je(r,Bt[s]),Z`<svg viewBox="0 0 200 200" aria-hidden="true">
          ${qt.map(([e,t],r)=>function(e,t,i){const r=2*Math.PI*e,s=null===t?0:De(t,0,100)/100;return K`<circle class="ring-track" cx="100" cy="100" r=${e} stroke-width="11"></circle>
    ${s>.004?K`<circle
            class="ring ${i}"
            cx="100"
            cy="100"
            r=${e}
            stroke-width="11"
            stroke-dasharray="${(r*s).toFixed(1)} ${r.toFixed(1)}"
            transform="rotate(-90 100 100)"
          ></circle>`:Q}`}(o[r],i.metrics[e].value,t))}
        </svg>
        <div class="centre">${Lt(e,s)}</div>`)}
    <div class="legend">
      ${qt.map(([t,o])=>jt(e,i.metrics[t].entity,"item "+(t===s?"chosen":""),Je(r,Bt[t]),Z`<span class="dot ${"blue"===o?"c1":o}"></span>
            <span class="name ellipsis">${Je(r,Bt[t])}</span>
            <span class="value" data-value=${t}>${rt(r,i.metrics[t].value)}</span>`))}
    </div>
  </div>`},gauge:(e,t)=>{const{model:i,lang:r}=e,s=Ht(t),{value:o}=i.metrics[s],a=Wt(e,s),n=null===o?0:De(o,0,100);return Z`<div class="hero hero-gauge" data-metric=${s}>
    ${jt(e,i.metrics[s].entity,"gauge",Je(r,Bt[s]),Z`<svg viewBox="0 0 200 172" aria-hidden="true">
          <defs>
            <linearGradient id="ss-gauge" gradientUnits="userSpaceOnUse" x1="24" y1="0" x2="176" y2="0">
              <stop offset="0" stop-color="#006FFF"></stop>
              <stop offset="0.55" stop-color="#3D8BFF"></stop>
              <stop offset="1" stop-color="#FFB547"></stop>
            </linearGradient>
          </defs>
          <path class="ring-track" d=${Dt} stroke-width="14" stroke-linecap="round"></path>
          ${n>.4?K`<path
                class="gauge-value"
                d=${Dt}
                stroke="url(#ss-gauge)"
                stroke-width="14"
                pathLength="100"
                stroke-dasharray="${n.toFixed(1)} 100"
              ></path>`:Q}
        </svg>
        <div class="centre">${Lt(e,s)}</div>`)}
    ${a}
    <div class="trio">
      ${qt.map(([t,s])=>jt(e,i.metrics[t].entity,"cell",Je(r,Bt[t]),Z`<div class="v" data-value=${t}>${rt(r,i.metrics[t].value)}</div>
            <div class="k ellipsis">
              <i class=${"blue"===s?"c1":`dot ${s}`}></i>${Je(r,"objectives_met"===t?"metric_objectives_short":"solar_use"===t?"metric_solar_use_short":Bt[t])}
            </div>`))}
    </div>
  </div>`},curve:(e,t)=>{const{model:i,lang:r,line:s}=e,o=Ht(t);return Z`<div class="hero hero-curve" data-metric=${o}>
    <div class="top">
      ${jt(e,i.metrics[o].entity,"figure-block",Je(r,Bt[o]),Z`${Lt(e,o)}`)}
      ${function(e){const{model:t,lang:i}=e;if(null===t.grid)return Q;const r=t.grid<0;return jt(e,t.budgetEntity,"gridnow "+(r?"":"in"),Je(i,r?"grid_to_now":"grid_from_now",{power:it(i,Math.abs(t.grid))}),Z`<span data-value="grid_now"
      >${Je(i,r?"grid_to_now":"grid_from_now",{power:it(i,Math.abs(t.grid))})}</span
    >`)}(e)}
    </div>
    ${s?Z`${Ct(e,s,"hero","")} ${Et(e,s,!0)}`:Q}
  </div>`},number:(e,t)=>{const{model:i,lang:r}=e,s=Ht(t);return Z`<div class="hero hero-number" data-metric=${s}>
    ${jt(e,i.metrics[s].entity,"figure-block",Je(r,Bt[s]),Z`${Lt(e,s)}`)}
    ${Wt(e,s)}
  </div>`}},split_now:{bar:e=>{const{model:t,lang:i}=e,r=t.loads.filter(e=>e.running),s=t.free||0,o=r.map(t=>({name:t.name,power:t.power||0,tone:t.tone,entity:t.entity,pulse:It(e,t)}));s>0&&o.push({name:Je(i,"split_free"),power:s,tone:"cfree",entity:t.budgetEntity,pulse:""});const a=o.reduce((e,t)=>e+t.power,0);return Z`<div class="split split-bar">
    <div class="cap">
      <span>${Je(i,"split_title")}</span>
      <b data-value="split_total">${null!==t.budget||r.length?it(i,a):"—"}</b>
    </div>
    <div class="bar">
      ${o.map(e=>Z`<i class=${e.tone} style="flex-grow:${Math.max(Math.round(e.power),1)}"></i>`)}
    </div>
    ${o.length?Z`<div class="keys">
          ${o.map(t=>jt(e,t.entity,`key ${t.pulse}`,`${t.name} ${it(i,t.power)}`,Z`<span class="dot ${t.tone}"></span>
                <span class="ellipsis">${t.name}</span>
                <span class="w">${it(i,t.power)}</span>`))}
        </div>`:Z`<div class="empty" style="margin-top:8px">${Je(i,"split_none")}</div>`}
  </div>`},flow:e=>{const{model:t,lang:i}=e,r=t.loads.filter(e=>e.running),s=t.free||0,o=r.reduce((e,t)=>e+(t.power||0),0)+s,a=null!==t.budget||r.length>0,n=Z`<span class="arrow" aria-hidden="true">${Nt}</span>`;return Z`<div class="split split-flow">
    <div class="flow">
      <div class="node source">
        ${Pt}
        <span class="ellipsis">${Je(i,"flow_sun")}</span>
        <b data-value="split_total">${a?it(i,o):"—"}</b>
      </div>
      ${r.map((t,r)=>Z`<span class="hop"
            >${0===r?n:Q}${jt(e,t.entity,`node chip ${It(e,t)}`,`${t.name} ${it(i,t.power)}`,Z`<span class="dot ${t.tone}"></span>
                <span class="ellipsis">${t.name}</span>
                <b>${it(i,t.power)}</b>`)}</span
          >`)}
      ${s>0?Z`<span class="hop"
            >${n}${jt(e,t.budgetEntity,"node chip left",`${Je(i,"split_free")} ${it(i,s)}`,Z`<span class="dot cfree"></span>
                <span class="ellipsis">${Je(i,"split_free")}</span>
                <b>${it(i,s)}</b>`)}</span
          >`:Q}
    </div>
    ${r.length||s>0?Q:Z`<div class="empty">${Je(i,"split_none")}</div>`}
  </div>`}},loads:{bars:(e,t)=>{const i=gt(e.model,t.loads);return i.length?Z`<div class="loads loads-bars rows">
    ${i.map(t=>{const i=t.objective,r=i&&null!==i.value?De(i.value,0,100):null;return jt(e,t.entity,`load ${It(e,t)}`,t.name,Z`<span class="prio" title=${Je(e.lang,"priority",{priority:Gt(t)})}
            >${Gt(t)}</span
          >
          <div class="name ellipsis" data-load=${t.name}>
            ${t.name}<small class="ellipsis">${function(e,t){const{lang:i}=e,r=et(i,"state",t.state);return t.running?`${r} · ${it(i,t.power)}`:r}(e,t)}</small>
          </div>
          ${Vt(e,t)}
          ${i?Z`<div class="track">
                <i class=${null!==r&&r>=99.95?"met":""} style="width:${r||0}%"></i>
              </div>`:Q}`)})}
  </div>`:Q},priorities:(e,t)=>{const i=gt(e.model,t.loads,!0);if(!i.length)return Q;const{lang:r}=e;return Z`<div class="loads loads-priorities prows">
    ${i.map(t=>{const i=function(e){return"starting"===e.state?{tone:"idle",key:"dot_starting"}:e.running?{tone:"ok live",key:"dot_running"}:"waiting"===e.state?{tone:"sun",key:"dot_waiting"}:"blocked"===e.state&&"waiting_request"===e.reason?{tone:"idle",key:"dot_idle"}:"blocked"===e.state&&"target_reached"!==e.reason?{tone:"bad",key:"dot_blocked"}:{tone:"",key:"dot_off"}}(t);return jt(e,t.entity,`prow ${It(e,t)}`,t.name,Z`<span class="n">${Gt(t)}</span>
          <span class="dot ${i.tone}" title=${Je(r,i.key)} data-dot=${i.key}></span>
          <div class="name ellipsis" data-load=${t.name}>
            ${t.name}<small class="ellipsis">${et(r,"reason",t.reason)}</small>
          </div>
          <span class="w">${t.running?it(r,t.power):""}</span>
          ${Vt(e,t)}`)})}
  </div>`},rings:(e,t)=>{const i=gt(e.model,t.loads).filter(e=>null!==e.objective);if(!i.length)return Q;const{lang:r}=e,s=2*Math.PI*26;return Z`<div class="loads loads-rings">
    ${i.map(t=>{const i=t.objective,o=null===i.value?0:De(i.value,0,100)/100,a=i.blocked?"bad":o>=.9995?"ok":"blue";return jt(e,t.entity,`lring ${It(e,t)}`,t.name,Z`<div class="lring-dial">
            <svg viewBox="0 0 64 64" aria-hidden="true">
              <circle class="ring-track" cx="32" cy="32" r=${26} stroke-width="6"></circle>
              ${o>.004?K`<circle
                    class="ring ${a}"
                    cx="32"
                    cy="32"
                    r=${26}
                    stroke-width="6"
                    stroke-dasharray="${(s*o).toFixed(1)} ${s.toFixed(1)}"
                    transform="rotate(-90 32 32)"
                  ></circle>`:Q}
            </svg>
            <span class="pct" data-ring=${t.name}
              >${null===i.value?"—":tt(r,Math.round(i.value))}</span
            >
          </div>
          <div class="name ellipsis" data-load=${t.name}>${t.name}</div>
          ${Vt(e,t)}`)})}
  </div>`}},figures:{tiles:(e,t)=>{const i=Xt(e,t);return i.length?Z`<div class="figures figures-tiles tiles">
    ${i.map(t=>jt(e,t.entity,"tile",t.name,Z`<div class="k ellipsis">${t.name}</div>
          <div class="v ${t.tone}" data-figure=${t.key}>${t.value}<small>${t.unit}</small></div>
          <div class="d ellipsis">${t.detail}</div>`))}
  </div>`:Q},row:(e,t)=>{const i=Xt(e,t).slice(0,3);return i.length?Z`<div
    class="figures figures-row figrow"
    style="grid-template-columns:repeat(${i.length},minmax(0,1fr))"
  >
    ${i.map(t=>jt(e,t.entity,"cell",t.name,Z`<div class="k ellipsis">${t.name}</div>
          <div class="v ${t.tone}" data-figure=${t.key}>${t.value}<small>${t.unit}</small></div>`))}
  </div>`:Q},inline:(e,t)=>{const i=Xt(e,t).slice(0,3);return i.length?Z`<div
    class="figures figures-inline figinline"
    style="grid-template-columns:repeat(${i.length},minmax(0,1fr))"
  >
    ${i.map(t=>jt(e,t.entity,"cell",t.name,Z`<div class="v ${t.tone}" data-figure=${t.key}>${t.value}<small>${t.unit}</small></div>
          <div class="k ellipsis">${t.name}</div>`))}
  </div>`:Q}},timeline:{strip:e=>Yt(e,"strip"),curve:e=>Yt(e,"curve")},footer:{sentence:e=>Z`<div class="footer footer-sentence">
    ${Ot}
    <div data-sentence>${function(e){const{model:t,lang:i}=e;if(null===t.mode)return Je(i,"footer_unknown");if("paused"===t.mode)return Je(i,"footer_paused");if("starting"===t.mode)return Je(i,"footer_starting");const r=[];if("zero_injection"===t.mode){const s=Ft(e);if(r.push(s?Je(i,"footer_export_limited",{reason:Kt(s)}):Je(i,"footer_export_limited_plain")),null!==t.curtailment&&t.curtailment>=1&&r.push(Je(i,"footer_curtailment",{power:it(i,t.curtailment)})),!t.loads.length||t.loads.some(e=>"paused"===e.reason))return r.push(Je(i,"footer_zero_injection")),t.shadow&&r.push(Je(i,"footer_shadow")),r.join(" ")}else t.measuring&&r.push(Je(i,"footer_measuring"));const s=e=>Kt(et(i,"reason",e.reason));if("no_solar"===t.mode){const e=t.loads.find(e=>e.running&&0===(e.reason||"").indexOf("grid_fill"));r.push(e?Je(i,"footer_no_solar_fill",{load:e.name}):Je(i,"footer_no_solar"))}else{const e=t.loads.filter(e=>e.running);e.length?r.push(Je(i,"footer_sharing",{power:it(i,e.reduce((e,t)=>e+(t.power||0),0)),loads:e.map(e=>Je(i,"load_power",{load:e.name,power:it(i,e.power)})).join(", ")})):null!==t.free&&t.free>0?r.push(Je(i,"footer_free",{power:it(i,t.free)})):r.push(Je(i,"footer_no_surplus"));const o=t.loads.find(e=>"blocked"===e.state&&"switched_off"===e.reason),a=t.loads.find(e=>e.managed&&!e.running&&Zt.has(e.reason||"")),n=t.loads.filter(e=>e.objective&&e.objective.counted);o?r.push(Je(i,"footer_blocked",{load:o.name,reason:s(o)})):a?r.push(Je(i,"footer_waits",{load:a.name,reason:s(a)})):n.length&&n.every(e=>null!==e.objective.value&&e.objective.value>=99.95)&&r.push(Je(i,"footer_all_met"))}const o=t.last;return o&&null!==o.time&&o.load&&e.now-o.time<6e5&&r.push(Je(i,"footer_last",{ago:ot(i,o.time,e.now),load:o.load,action:Kt(et(i,"action",o.action))})),t.shadow&&r.push(Je(i,"footer_shadow")),r.join(" ")}(e)}</div>
  </div>`,last_decision:e=>{const{model:t,lang:i}=e,r=t.last,s=r?Z`<b
          >${Je(i,"last_line",{action:et(i,"action",r.action),load:r.load||"—"})}</b
        >${null!==r.time?Z` · ${ot(i,r.time,e.now)}`:Q}${r.shadow?Z` · ${Je(i,"simulated")}`:Q}
        ${r.reason?Z`<div>${et(i,"reason",r.reason)}</div>`:Q}`:Z`${Je(i,"last_none")}`;return jt(e,t.lastEntity,"footer footer-last",Je(i,"last_decision"),Z`${Ut}
      <div data-last>
        <div>${Je(i,"last_decision")}</div>
        ${s}
      </div>`)}}};const Qt=p`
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
  .v.bad {
    color: var(--ss-bad);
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
  .limit-band {
    fill: var(--ss-bad);
    opacity: 0.1;
  }
  .area.curtail {
    fill: var(--ss-bad);
    opacity: 0.16;
  }
  .curtail-line {
    fill: none;
    stroke: var(--ss-bad);
    stroke-width: 1.5;
    stroke-dasharray: 5 4;
    stroke-linecap: round;
    vector-effect: non-scaling-stroke;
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
  .strip-bar i.limit-band {
    background: var(--ss-bad-soft);
    box-shadow: inset 0 3px 0 var(--ss-bad);
    pointer-events: none;
  }
  .limited {
    background: var(--ss-bad-soft);
    box-shadow: inset 0 0 0 1px var(--ss-bad);
  }
  .curtail {
    background: var(--ss-bad);
    opacity: 0.55;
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

  ${function(e,t,i){const r=i.map(([e,t])=>`${e}{${t}}`).join(""),s=i.map(([e,i])=>`${(e=>e.split(",").map(e=>`:host(.${t}) ${e.trim()}`).join(","))(e)}{${i}}`).join("");return u(`@container (${e}){${r}}${s}`)}("max-width: 380px","ss-narrow",[["ha-card","padding:14px"],[".hero-rings","grid-template-columns:minmax(0,1fr);gap:10px"],[".dial","max-width:180px;margin:0 auto"],[".legend","grid-template-columns:repeat(3,minmax(0,1fr))"],[".legend .item","grid-template-columns:minmax(0,1fr);gap:2px;justify-items:center;text-align:center;padding:4px 0"],[".legend .name","font-size:11.5px"],[".gauge","max-width:190px"],[".big","font-size:38px"],[".tiles","grid-template-columns:minmax(0,1fr)"],[".tile .v","font-size:22px"],[".figrow .cell","padding:8px 9px"],[".figrow .v","font-size:16px"],[".prow","gap:8px"],[".hero-curve .top","grid-template-columns:minmax(0,1fr)"],[".gridnow","justify-self:start"],[".plot.curve","height:128px"],[".hero-number .big","font-size:56px"],[".figinline .v","font-size:18px"],[".figinline .cell","padding:2px 3px"],[".tip","min-width:150px"]])}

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
`,ei="undefined"!=typeof CSS&&"function"==typeof CSS.supports&&CSS.supports("container-type","inline-size");class ti extends fe{constructor(){super(...arguments),this.refreshMs=3e5,this._failed=!1,this._tick=0,this._probe=null,this._loading=!1,this._changed={},this._retryAt=0,this._setProbe=e=>{const t=this._probe;e!==t&&(e&&t&&e.key===t.key&&e.index===t.index||(this._probe=e))},this._open=e=>{e&&this.dispatchEvent(new CustomEvent("hass-more-info",{detail:{entityId:e},bubbles:!0,composed:!0}))}}static getConfigElement(){return document.createElement("solarsplit-card-editor")}static getStubConfig(){return{}}setConfig(e){if(!e||"object"!=typeof e)throw new Error("Invalid configuration");this._config={...e},this._resolved=Pe(this._config)}getCardSize(){return 8}getGridOptions(){return{columns:12,min_columns:6,rows:"auto",min_rows:3}}get _lang(){return Ke(this.hass,this._config?this._config.language:void 0)}connectedCallback(){super.connectedCallback(),ei||!("ResizeObserver"in window)||this._sizer||(this._sizer=new ResizeObserver(e=>{const t=e[0].contentRect.width;t&&this.classList.toggle("ss-narrow",t<=380)}),this._sizer.observe(this)),this._refresh=window.setInterval(()=>this._load(!0),this.refreshMs),this._ticker=window.setInterval(()=>this._tick+=1,3e4)}disconnectedCallback(){super.disconnectedCallback(),this._sizer&&(this._sizer.disconnect(),this._sizer=void 0),window.clearInterval(this._refresh),window.clearInterval(this._ticker)}willUpdate(e){if(e.has("_config")){const e=this._config,t=e&&"auto"===e.theme?"auto":"glass";this.getAttribute("theme")!==t&&this.setAttribute("theme",t),this.classList.toggle("ss-still",Boolean(e&&!1===e.animations))}this._load(!1)}shouldUpdate(e){const t=Boolean(this.hass&&this.hass.themes&&!0===this.hass.themes.darkMode);if(this.hasAttribute("dark")!==t&&this.toggleAttribute("dark",t),e.size>1||!e.has("hass"))return!0;const i=e.get("hass");if(!i||!this.hass||!this._day)return!0;const r=this._config?this._config.language:void 0;if(Ke(i,r)!==Ke(this.hass,r)||Ze(i)!==Ze(this.hass))return!0;const s=Object.values(this._day.entities);for(const e of this._day.managed_loads||[])s.push(...Object.values(e.entities));for(const e of s)if(i.states[e]!==this.hass.states[e])return!0;return!1}_load(e){if(!this.hass||!this._config||this._loading)return;const t=this._config.entry_id||null;if(!e){if(this._day&&this._loadedEntry===t)return;if(this._failed&&this._loadedEntry===t&&Date.now()<this._retryAt)return}this._loading=!0,this._loadedEntry=t,Be(this.hass,t||void 0).then(e=>{this._day=e,this._failed=!1}).catch(()=>{e&&this._day||(this._day=void 0,this._failed=!0,this._retryAt=Date.now()+3e4,window.setTimeout(()=>this.requestUpdate(),30100))}).then(()=>{this._loading=!1})}_pulsing(e){const t=Date.now(),i={};for(const t of e.loads)i[t.id]=`${t.state}/${t.running}`;const r=this._states;if(this._states=i,r)for(const e of Object.keys(i))void 0!==r[e]&&r[e]!==i[e]&&0!==r[e].indexOf("null/")&&0!==i[e].indexOf("null/")&&(this._changed[e]=t,window.setTimeout(()=>this.requestUpdate(),3250));const s=new Set;for(const e of Object.keys(this._changed))t-this._changed[e]<3200?s.add(e):delete this._changed[e];return s}render(){try{const e=this._renderCard();return this._lastError=void 0,e}catch(e){const t=e instanceof Error?e.message:String(e);return t!==this._lastError&&(this._lastError=t,console.error("SolarSplit: the card could not be drawn",e)),Z`<ha-card>
        <div class="message">
          <b>${Je(this._lang,"render_error")}</b>
          <code>${t}</code>
        </div>
      </ha-card>`}}_renderCard(){const e=this._lang,t=this._config;if(!this.hass||!t||!this._resolved)return Z``;if(!this._day)return Z`<ha-card>
        <div class="message">
          ${this._failed?Z`<b>${Je(e,"error")}</b>${Je(e,"error_hint")}`:Je(e,"loading")}
        </div>
      </ha-card>`;const i=pt(this.hass,this._day,"7d"===t.period?"7d":"today"),r=Date.now(),s=function(e,t,i){const r=e.slot_minutes||5,s=Array.isArray(e.slots)?e.slots:[];if(!s.length)return null;let o=360,a=1200;s.forEach((e,t)=>{e&&null!==e.production&&e.production>0&&(o=Math.min(o,60*Math.floor(t*r/60)),a=Math.max(a,60*Math.ceil((t+1)*r/60)))}),a=Math.min(a,s.length*r);const n=Math.max(1,Math.round(15/r)),l=[],d=new Set;for(let e=o;e<a;e+=n*r){const t=Math.round(e/r),i=s.slice(t,t+n).filter(e=>Boolean(e)&&e.seconds>0),o={start:e,known:i.length>0,production:null,export:0,import:0,loads:{},avoidable:0,surplus:0,taken:{},limited:!1,curtailed:0};if(i.length){const e=i.filter(e=>null!==e.production);e.length&&(o.production=nt(e,e=>e.production||0)),o.export=nt(i,e=>e.export||0),o.import=nt(i,e=>e.import||0);const t=new Set;for(const e of i)for(const i of Object.keys(e.loads||{}))t.add(i);let r=0;t.forEach(e=>{const t=nt(i,t=>t.loads&&t.loads[e]||0);t<=0||(o.loads[e]=t,r+=t)}),o.surplus=Math.max(r+o.export-o.import,0),o.limited=nt(i,e=>e.export_limited?1:0)>=.5,o.curtailed=nt(i,e=>e.curtailed||0),o.avoidable=Math.min(nt(i,e=>e.avoidable_spill||0),o.export+o.curtailed);const s=r>0?Math.min(1,o.surplus/r):0;for(const e of Object.keys(o.loads))o.taken[e]=o.loads[e]*s,o.loads[e]>=at&&d.add(e)}l.push(o)}if(!l.some(e=>e.known))return null;const c=Date.parse(e.start),u=Number.isFinite(c)?(t-c)/6e4:NaN,p=e=>i.indexOf(e)<0?i.length:i.indexOf(e);return{buckets:l,from:o,to:a,now:u>=o&&u<=a?u:null,peak:l.reduce((e,t)=>Math.max(e,t.surplus+t.curtailed),0),importPeak:l.reduce((e,t)=>Math.max(e,t.import),0),loads:Array.from(d).sort((e,t)=>p(e)-p(t)||(e<t?-1:1)),names:e.loads||{},avoidable:l.some(e=>e.avoidable>=at),exported:l.some(e=>e.export-e.avoidable>=at),grid:l.some(e=>e.import>=at),limited:l.some(e=>e.limited),curtailed:l.some(e=>e.curtailed>=at)}}(this._day,r,i.loads.map(e=>e.id)),o=this._probe&&s&&this._probe.index<s.buckets.length?this._probe:null,a={lang:e,model:i,title:t.title||Je(e,"title"),now:r,line:s,hour12:st(this.hass,e),probe:o,setProbe:this._setProbe,pulsing:this._pulsing(i),open:this._open},n=this._resolved.sections.filter(Ne).map(e=>Jt[e.type][e.style](a,e)).filter(e=>e!==Q);return Z`<ha-card>
      ${n.length?Z`<div class="sections">${n}</div>`:Z`<div class="message">${Je(e,"nothing")}</div>`}
    </ha-card>`}}ti.properties={hass:{attribute:!1},_config:{state:!0},_day:{state:!0},_failed:{state:!0},_tick:{state:!0},_probe:{state:!0}},ti.styles=Qt;const ii=2;let ri=class{constructor(e){}get _$AU(){return this._$AM._$AU}_$AT(e,t,i){this._$Ct=e,this._$AM=t,this._$Ci=i}_$AS(e,t){return this.update(e,t)}update(e,t){return this.render(...t)}};const{I:si}=he,oi=e=>e,ai=()=>document.createComment(""),ni=(e,t,i)=>{var r;const s=e._$AA.parentNode,o=void 0===t?e._$AB:t._$AA;if(void 0===i){const t=s.insertBefore(ai(),o),r=s.insertBefore(ai(),o);i=new si(t,r,e,e.options)}else{const t=i._$AB.nextSibling,a=i._$AM,n=a!==e;if(n){let t;null===(r=i._$AQ)||void 0===r||r.call(i,e),i._$AM=e,void 0!==i._$AP&&(t=e._$AU)!==a._$AU&&i._$AP(t)}if(t!==o||n){let e=i._$AA;for(;e!==t;){const t=oi(e).nextSibling;oi(s).insertBefore(e,o),e=t}}}return i},li=(e,t,i=e)=>(e._$AI(t,i),e),di={},ci=(e,t=di)=>e._$AH=t,ui=e=>{e._$AR(),e._$AA.remove()},pi=(e,t,i)=>{const r=new Map;for(let s=t;s<=i;s++)r.set(e[s],s);return r},hi=(e=>(...t)=>({_$litDirective$:e,values:t}))(class extends ri{constructor(e){if(super(e),e.type!==ii)throw Error("repeat() can only be used in text expressions")}dt(e,t,i){let r;void 0===i?i=t:void 0!==t&&(r=t);const s=[],o=[];let a=0;for(const t of e)s[a]=r?r(t,a):a,o[a]=i(t,a),a++;return{values:o,keys:s}}render(e,t,i){return this.dt(e,t,i).values}update(e,[t,i,r]){var s;const o=(e=>e._$AH)(e),{values:a,keys:n}=this.dt(t,i,r);if(!Array.isArray(o))return this.ut=n,a;const l=null!==(s=this.ut)&&void 0!==s?s:this.ut=[],d=[];let c,u,p=0,h=o.length-1,g=0,_=a.length-1;for(;p<=h&&g<=_;)if(null===o[p])p++;else if(null===o[h])h--;else if(l[p]===n[g])d[g]=li(o[p],a[g]),p++,g++;else if(l[h]===n[_])d[_]=li(o[h],a[_]),h--,_--;else if(l[p]===n[_])d[_]=li(o[p],a[_]),ni(e,d[_+1],o[p]),p++,_--;else if(l[h]===n[g])d[g]=li(o[h],a[g]),ni(e,o[p],o[h]),h--,g++;else if(void 0===c&&(c=pi(n,g,_),u=pi(l,p,h)),c.has(l[p]))if(c.has(l[h])){const t=u.get(n[g]),i=void 0!==t?o[t]:null;if(null===i){const t=ni(e,o[p]);li(t,a[g]),d[g]=t}else d[g]=li(i,a[g]),ni(e,o[p],i),o[t]=null;g++}else ui(o[h]),h--;else ui(o[p]),p++;for(;g<=_;){const t=ni(e,d[_+1]);li(t,a[g]),d[g++]=t}for(;p<=h;){const e=o[p++];null!==e&&ui(e)}return this.ut=n,ci(e,d),J}}),gi="#3D8BFF",_i="#FFB547",fi="#2DD4BF",mi="#A78BFA";function vi(e){return Z`<svg class="thumb" viewBox="0 0 48 30" aria-hidden="true" fill="none">${e}</svg>`}const yi={"header.full":vi(K`
    <rect x="4" y="9" width="11" height="11" rx="3.5" fill=${gi} opacity="0.35"></rect>
    <rect x="19" y="10" width="14" height="3.5" rx="1.7" fill="currentColor"></rect>
    <rect x="19" y="16" width="10" height="2.5" rx="1.2" fill="currentColor" opacity="0.4"></rect>
    <rect x="35" y="11.5" width="9" height="6" rx="3" fill=${fi} opacity="0.6"></rect>
  `),"header.minimal":vi(K`
    <rect x="4" y="13" width="18" height="3.5" rx="1.7" fill="currentColor"></rect>
    <circle cx="36" cy="14.8" r="2" fill=${fi}></circle>
    <rect x="40" y="13.5" width="5" height="2.5" rx="1.2" fill="currentColor" opacity="0.4"></rect>
  `),"hero.rings":vi(K`
    <circle cx="24" cy="15" r="12" stroke=${_i} stroke-width="2.4" stroke-dasharray="58 80" transform="rotate(-90 24 15)"></circle>
    <circle cx="24" cy="15" r="8.4" stroke=${gi} stroke-width="2.4" stroke-dasharray="44 60" transform="rotate(-90 24 15)"></circle>
    <circle cx="24" cy="15" r="4.8" stroke=${fi} stroke-width="2.4" stroke-dasharray="20 40" transform="rotate(-90 24 15)"></circle>
  `),"hero.gauge":vi(K`
    <path d="M12.7 24.3 A13 13 0 1 1 35.3 24.3" stroke="currentColor" opacity="0.25" stroke-width="3" stroke-linecap="round"></path>
    <path d="M12.7 24.3 A13 13 0 0 1 30 6.5" stroke=${gi} stroke-width="3" stroke-linecap="round"></path>
    <rect x="20" y="15" width="8" height="4" rx="2" fill="currentColor"></rect>
  `),"hero.curve":vi(K`
    <path d="M4 24 C12 24 14 7 24 7 S36 24 44 24 Z" fill=${gi} opacity="0.45"></path>
    <path d="M4 24 C12 24 14 7 24 7 S36 24 44 24" stroke=${_i} stroke-width="1.6"></path>
    <path d="M4 24h40" stroke="currentColor" opacity="0.3"></path>
  `),"hero.number":vi(K`
    <rect x="13" y="8" width="16" height="11" rx="3" fill="currentColor"></rect>
    <rect x="31" y="13" width="5" height="6" rx="1.5" fill="currentColor" opacity="0.4"></rect>
    <rect x="15" y="22" width="18" height="2.5" rx="1.2" fill="currentColor" opacity="0.4"></rect>
  `),"split_now.bar":vi(K`
    <rect x="4" y="11" width="19" height="6" rx="3" fill=${gi}></rect>
    <rect x="24" y="11" width="12" height="6" rx="3" fill=${gi} opacity="0.55"></rect>
    <rect x="37" y="11" width="7" height="6" rx="3" fill=${_i} opacity="0.7"></rect>
    <rect x="4" y="21" width="12" height="2.5" rx="1.2" fill="currentColor" opacity="0.4"></rect>
    <rect x="20" y="21" width="12" height="2.5" rx="1.2" fill="currentColor" opacity="0.4"></rect>
  `),"split_now.flow":vi(K`
    <circle cx="8" cy="15" r="4" fill=${_i}></circle>
    <path d="M14 15h5" stroke="currentColor" opacity="0.5" stroke-width="1.5"></path>
    <rect x="20" y="11" width="10" height="8" rx="4" fill=${gi}></rect>
    <rect x="32" y="11" width="10" height="8" rx="4" fill=${gi} opacity="0.55"></rect>
  `),"loads.bars":vi(K`
    <rect x="4" y="6" width="16" height="2.5" rx="1.2" fill="currentColor"></rect>
    <rect x="4" y="10.5" width="40" height="3" rx="1.5" fill="currentColor" opacity="0.2"></rect>
    <rect x="4" y="10.5" width="40" height="3" rx="1.5" fill=${fi}></rect>
    <rect x="4" y="18" width="12" height="2.5" rx="1.2" fill="currentColor"></rect>
    <rect x="4" y="22.5" width="40" height="3" rx="1.5" fill="currentColor" opacity="0.2"></rect>
    <rect x="4" y="22.5" width="22" height="3" rx="1.5" fill=${gi}></rect>
  `),"loads.priorities":vi(K`
    <circle cx="7" cy="8" r="2.2" fill=${fi}></circle>
    <rect x="12" y="6.7" width="18" height="2.6" rx="1.3" fill="currentColor"></rect>
    <rect x="36" y="6.7" width="8" height="2.6" rx="1.3" fill="currentColor" opacity="0.4"></rect>
    <circle cx="7" cy="15" r="2.2" fill=${_i}></circle>
    <rect x="12" y="13.7" width="14" height="2.6" rx="1.3" fill="currentColor"></rect>
    <rect x="36" y="13.7" width="8" height="2.6" rx="1.3" fill="currentColor" opacity="0.4"></rect>
    <circle cx="7" cy="22" r="2.2" stroke="currentColor" opacity="0.6" stroke-width="1.2"></circle>
    <rect x="12" y="20.7" width="16" height="2.6" rx="1.3" fill="currentColor"></rect>
  `),"loads.rings":vi(K`
    <circle cx="10" cy="15" r="5.5" stroke=${fi} stroke-width="2.2"></circle>
    <circle cx="24" cy="15" r="5.5" stroke=${gi} stroke-width="2.2" stroke-dasharray="22 40" transform="rotate(-90 24 15)"></circle>
    <circle cx="38" cy="15" r="5.5" stroke=${gi} stroke-width="2.2" stroke-dasharray="10 40" transform="rotate(-90 38 15)"></circle>
  `),"figures.tiles":vi(K`
    <rect x="4" y="4" width="19" height="10" rx="2.5" fill="currentColor" opacity="0.22"></rect>
    <rect x="25" y="4" width="19" height="10" rx="2.5" fill="currentColor" opacity="0.22"></rect>
    <rect x="4" y="16" width="19" height="10" rx="2.5" fill="currentColor" opacity="0.22"></rect>
    <rect x="25" y="16" width="19" height="10" rx="2.5" fill="currentColor" opacity="0.22"></rect>
    <rect x="7" y="8" width="9" height="3" rx="1.5" fill=${fi}></rect>
    <rect x="28" y="8" width="9" height="3" rx="1.5" fill=${_i}></rect>
    <rect x="7" y="20" width="9" height="3" rx="1.5" fill=${mi}></rect>
    <rect x="28" y="20" width="9" height="3" rx="1.5" fill="currentColor"></rect>
  `),"figures.row":vi(K`
    <rect x="4" y="9" width="12" height="12" rx="2.5" fill="currentColor" opacity="0.22"></rect>
    <rect x="18" y="9" width="12" height="12" rx="2.5" fill="currentColor" opacity="0.22"></rect>
    <rect x="32" y="9" width="12" height="12" rx="2.5" fill="currentColor" opacity="0.22"></rect>
    <rect x="6.5" y="14" width="7" height="3" rx="1.5" fill=${fi}></rect>
    <rect x="20.5" y="14" width="7" height="3" rx="1.5" fill=${_i}></rect>
    <rect x="34.5" y="14" width="7" height="3" rx="1.5" fill=${mi}></rect>
  `),"figures.inline":vi(K`
    <rect x="5" y="11" width="9" height="4" rx="2" fill=${fi}></rect>
    <rect x="19.5" y="11" width="9" height="4" rx="2" fill=${_i}></rect>
    <rect x="34" y="11" width="9" height="4" rx="2" fill=${mi}></rect>
    <rect x="5" y="18" width="9" height="2" rx="1" fill="currentColor" opacity="0.4"></rect>
    <rect x="19.5" y="18" width="9" height="2" rx="1" fill="currentColor" opacity="0.4"></rect>
    <rect x="34" y="18" width="9" height="2" rx="1" fill="currentColor" opacity="0.4"></rect>
  `),"timeline.strip":vi(K`
    <rect x="4" y="11" width="40" height="8" rx="4" fill="currentColor" opacity="0.18"></rect>
    <rect x="10" y="11" width="12" height="8" fill=${gi}></rect>
    <rect x="22" y="11" width="8" height="8" fill=${_i} opacity="0.7"></rect>
    <rect x="30" y="11" width="5" height="8" fill=${mi}></rect>
    <path d="M33 8v14" stroke="currentColor" stroke-width="1.4"></path>
  `),"timeline.curve":vi(K`
    <path d="M4 22 C12 22 15 10 24 10 S36 22 44 22 Z" fill=${gi} opacity="0.45"></path>
    <path d="M4 22h40" stroke="currentColor" opacity="0.3"></path>
    <path d="M31 7v17" stroke="currentColor" stroke-width="1.4"></path>
  `),"footer.sentence":vi(K`
    <circle cx="8" cy="12" r="3" stroke=${gi} stroke-width="1.5"></circle>
    <rect x="14" y="10" width="30" height="2.6" rx="1.3" fill="currentColor" opacity="0.6"></rect>
    <rect x="14" y="16" width="22" height="2.6" rx="1.3" fill="currentColor" opacity="0.6"></rect>
  `),"footer.last_decision":vi(K`
    <circle cx="9" cy="15" r="5" stroke=${gi} stroke-width="1.5"></circle>
    <path d="M9 12v3l2 1.3" stroke=${gi} stroke-width="1.5" stroke-linecap="round"></path>
    <rect x="18" y="10" width="18" height="3" rx="1.5" fill="currentColor"></rect>
    <rect x="18" y="16.5" width="12" height="2.5" rx="1.2" fill="currentColor" opacity="0.4"></rect>
  `),"preset.rings":vi(K`
    <circle cx="13" cy="15" r="8" stroke=${_i} stroke-width="2" stroke-dasharray="38 60" transform="rotate(-90 13 15)"></circle>
    <circle cx="13" cy="15" r="5" stroke=${fi} stroke-width="2" stroke-dasharray="20 40" transform="rotate(-90 13 15)"></circle>
    <rect x="26" y="8" width="18" height="3" rx="1.5" fill=${gi}></rect>
    <rect x="26" y="14" width="18" height="2.5" rx="1.2" fill="currentColor" opacity="0.4"></rect>
    <rect x="26" y="19.5" width="12" height="2.5" rx="1.2" fill="currentColor" opacity="0.4"></rect>
  `),"preset.cockpit":vi(K`
    <path d="M7 19 A8 8 0 1 1 21 19" stroke=${gi} stroke-width="2.4" stroke-linecap="round"></path>
    <rect x="27" y="6" width="8" height="7" rx="2" fill="currentColor" opacity="0.25"></rect>
    <rect x="36.5" y="6" width="8" height="7" rx="2" fill="currentColor" opacity="0.25"></rect>
    <rect x="27" y="15" width="8" height="7" rx="2" fill="currentColor" opacity="0.25"></rect>
    <rect x="36.5" y="15" width="8" height="7" rx="2" fill="currentColor" opacity="0.25"></rect>
    <rect x="4" y="24.5" width="40" height="2.5" rx="1.2" fill=${_i} opacity="0.6"></rect>
  `),"preset.river":vi(K`
    <path d="M4 20 C12 20 14 6 24 6 S36 20 44 20 Z" fill=${gi} opacity="0.45"></path>
    <path d="M4 20 C12 20 14 6 24 6 S36 20 44 20" stroke=${_i} stroke-width="1.5"></path>
    <rect x="4" y="23.5" width="40" height="2.5" rx="1.2" fill="currentColor" opacity="0.4"></rect>
  `),"preset.custom":vi(K`
    <path d="M6 9h36M6 15h36M6 21h36" stroke="currentColor" opacity="0.35" stroke-width="1.5" stroke-linecap="round"></path>
    <circle cx="16" cy="9" r="2.6" fill=${gi}></circle>
    <circle cx="31" cy="15" r="2.6" fill=${_i}></circle>
    <circle cx="21" cy="21" r="2.6" fill=${fi}></circle>
  `)},bi=Z`<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
    <circle cx="9" cy="6" r="1.7"></circle>
    <circle cx="15" cy="6" r="1.7"></circle>
    <circle cx="9" cy="12" r="1.7"></circle>
    <circle cx="15" cy="12" r="1.7"></circle>
    <circle cx="9" cy="18" r="1.7"></circle>
    <circle cx="15" cy="18" r="1.7"></circle>
  </svg>`,xi=Z`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true">
    <path d="M3 3l18 18M10.6 6.2A9.6 9.6 0 0 1 12 6c5 0 8.5 4 9.5 6a13 13 0 0 1-2.6 3.4M6.4 7.6A13 13 0 0 0 2.5 12c1 2 4.5 6 9.5 6a9.6 9.6 0 0 0 3.6-.700"></path>
    <path d="M9.9 10a3 3 0 0 0 4.1 4.1"></path>
  </svg>`,wi=Z`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
    <path d="M6 9l6 6 6-6"></path>
  </svg>`;class $i extends fe{constructor(){super(...arguments),this._config={},this._open=null,this._dragging=null,this._order=null,this._asked=!1,this._dragMove=e=>{if(!this._dragging||!this._order)return;const t=Array.from(this.renderRoot.querySelectorAll(".row"));let i=t.length-1;for(let r=0;r<t.length;r+=1){const s=t[r].getBoundingClientRect();if(e.clientY<s.top+s.height/2){i=r;break}}const r=this._order.indexOf(this._dragging);if(r<0||r===i)return;const s=[...this._order];s.splice(i,0,s.splice(r,1)[0]),this._order=s},this._dragEnd=()=>{this._dragStop();const e=this._order,t=e&&e.join()!==this._shownOrder().join();this._dragging=null,this._order=null,e&&t&&this._reorder(e)}}setConfig(e){this._config={...e}}willUpdate(){if(!this.hass)return;var e;this._asked||(this._asked=!0,(e=this.hass,e.callWS({type:"solarsplit/entries"})).then(e=>this._entries=e).catch(()=>this._entries=[]));const t=this._config.entry_id||null;this._askedEntry!==t&&(this._askedEntry=t,Be(this.hass,t||void 0).then(e=>this._day=e).catch(()=>this._day=void 0))}get _lang(){return Ke(this.hass,this._config.language)}get _resolved(){return Pe(this._config)}_emit(e){this._config=e,this.dispatchEvent(new CustomEvent("config-changed",{detail:{config:e},bubbles:!0,composed:!0}))}_set(e,t){const i={...this._config};""===t||null==t||t===Ee[e]?delete i[e]:i[e]=t,this._emit(i)}_saveSections(e,t=this._resolved.preset){this._emit(Re(this._config,t,e))}_pickPreset(e){const t="custom"===e?this._resolved.sections:Ce[e].map(e=>({...e}));this._emit(Re(this._config,e,t))}_change(e,t){const i=this._resolved.sections.map(e=>({...e})),r=i.find(t=>t.type===e);r&&(t(r),this._saveSections(i))}_hide(e){this._open===e&&(this._open=null),this._change(e,e=>e.hidden=!0)}_add(e){const t=this._resolved.sections.map(e=>({...e})),i=t.find(t=>t.type===e);if(!i)return;delete i.hidden;const r=t.filter(e=>e!==i),s=r.filter(e=>!e.hidden);this._saveSections([...s,i,...r.filter(e=>e.hidden)])}_reorder(e){const t=this._resolved.sections;this._saveSections([...e.map(e=>t.find(t=>t.type===e)),...t.filter(e=>e.hidden)])}_shownOrder(){return this._resolved.sections.filter(e=>!e.hidden).map(e=>e.type)}_handleKey(e,t){const i="ArrowUp"===e.key?-1:"ArrowDown"===e.key?1:0;if(!i)return;e.preventDefault();const r=this._shownOrder(),s=r.indexOf(t),o=s+i;s<0||o<0||o>=r.length||(r.splice(o,0,r.splice(s,1)[0]),this._reorder(r))}_dragStart(e,t){"mouse"===e.pointerType&&0!==e.button||(e.preventDefault(),this._dragStop(),this._dragging=t,this._order=this._shownOrder(),window.addEventListener("pointermove",this._dragMove),window.addEventListener("pointerup",this._dragEnd),window.addEventListener("pointercancel",this._dragEnd))}_dragStop(){window.removeEventListener("pointermove",this._dragMove),window.removeEventListener("pointerup",this._dragEnd),window.removeEventListener("pointercancel",this._dragEnd)}disconnectedCallback(){super.disconnectedCallback(),this._dragStop(),this._dragging=null,this._order=null}_entrySelector(){const e=this._lang,t=Je(e,"ed_entry");if(customElements.get("ha-selector"))return Z`<ha-selector
        .hass=${this.hass}
        .selector=${{config_entry:{integration:"solarsplit"}}}
        .value=${this._config.entry_id}
        .label=${t}
        .required=${!1}
        @value-changed=${e=>{e.stopPropagation(),this._set("entry_id",e.detail.value)}}
      ></ha-selector>`;const i=this._entries||[];return Z`<label class="field">
      <span>${t}</span>
      <select
        data-key="entry_id"
        @change=${e=>this._set("entry_id",e.target.value)}
      >
        <option value="" ?selected=${!this._config.entry_id}>
          ${1===i.length?`${i[0].title} ${Je(e,"ed_only_entry")}`:"—"}
        </option>
        ${i.map(e=>Z`<option value=${e.entry_id} ?selected=${e.entry_id===this._config.entry_id}>
              ${e.title}
            </option>`)}
      </select>
    </label>`}_choice(e,t,i,r,s={}){return Z`<button
      type="button"
      class="choice ${i?"on":""} ${s.thumb?"pic":""}"
      data-choice=${e}
      aria-pressed=${i?"true":"false"}
      aria-label=${t}
      @click=${r}
    >
      <span class="in">
        ${s.thumb||Q}
        <span class="txt">${t}</span>
      </span>
    </button>`}_summary(e){const t=this._lang,i=Je(t,`style_${e.style}`);if("hero"===e.type)return`${i} · ${Je(t,`metric_${e.metric||"day_score"}`)}`;if("figures"===e.type)return`${i} · ${Je(t,"ed_count",{count:Ue(e).length,total:xe.length})}`;if("loads"===e.type&&e.loads){const r=this._day&&this._day.managed_loads?this._day.managed_loads.length:e.loads.length;return`${i} · ${Je(t,"ed_count",{count:e.loads.length,total:r})}`}return i}_options(e){const t=this._lang,i=e.type,r=this._resolved.sections.find(e=>"hero"===e.type);return Z`<div class="body">
      <div class="label">${Je(t,"ed_style")}</div>
      <div class="choices styles" role="group" aria-label=${Je(t,"ed_style")}>
        ${ye[i].map(s=>"timeline"===i&&"curve"===s&&r&&"curve"===r.style&&!r.hidden?Q:this._choice(`${i}.${s}`,Je(t,`style_${s}`),e.style===s,()=>this._change(i,e=>e.style=s),{thumb:yi[`${i}.${s}`]}))}
      </div>
      ${"hero"===i?Z`<div class="label">${Je(t,"ed_metric")}</div>
            <div class="choices" role="group" aria-label=${Je(t,"ed_metric")}>
              ${be.map(r=>this._choice(`metric.${r}`,Je(t,`metric_${r}`),(e.metric||"day_score")===r,()=>this._change(i,e=>e.metric=r)))}
            </div>`:Q}
      ${"loads"===i?this._loadOptions(e):Q}
      ${"figures"===i?this._figureOptions(e):Q}
    </div>`}_loadOptions(e){const t=this._lang,i=this._day&&this._day.managed_loads||[],r=e.loads,s=(e,t)=>this._change("loads",i=>{const r=(i.loads||[]).filter(i=>i!==e&&i!==t);(i.loads||[]).length!==r.length||r.push(e),r.length?i.loads=r:delete i.loads});return Z`<div class="label">${Je(t,"ed_loads")}</div>
      <div class="choices" role="group" aria-label=${Je(t,"ed_loads")}>
        ${this._choice("loads.all",Je(t,"ed_loads_all"),!r,()=>this._change("loads",e=>delete e.loads))}
        ${i.map(e=>this._choice(`loads.${e.name}`,e.name,Boolean(r&&(r.includes(e.id)||r.includes(e.name))),()=>s(e.id,e.name)))}
      </div>
      ${i.length?Q:Z`<p class="hint">${Je(t,"ed_loads_none")}</p>`}`}_figureOptions(e){const t=this._lang,i=Ue(e),r=e=>this._change("figures",t=>{const i=Ue(t),r=i.includes(e)?i.filter(t=>t!==e):[...i,e];r.length&&(t.figures=r)});return Z`<div class="label">${Je(t,"ed_figures")}</div>
      <div class="choices" role="group" aria-label=${Je(t,"ed_figures")}>
        ${xe.map(e=>this._choice(`figures.${e}`,Je(t,`figure_${e}`),i.includes(e),()=>r(e)))}
      </div>`}_row(e){const t=this._lang,i=e.type,r=Je(t,`section_${i}`),s=this._open===i,o=()=>{this._open=s?null:i};return Z`<div
      class="row ${s?"open":""} ${this._dragging===i?"dragging":""}"
      role="listitem"
      data-section=${i}
    >
      <div class="line">
        <button
          type="button"
          class="icon handle"
          aria-label=${Je(t,"ed_move",{name:r})}
          title=${Je(t,"ed_move",{name:r})}
          @pointerdown=${e=>this._dragStart(e,i)}
          @keydown=${e=>this._handleKey(e,i)}
        >
          <span class="in">${bi}</span>
        </button>
        <div class="what" @click=${o}>
          <div class="name">${r}</div>
          <div class="sum" data-summary=${i}>${this._summary(e)}</div>
        </div>
        <button
          type="button"
          class="icon hide"
          aria-label=${Je(t,"ed_hide",{name:r})}
          title=${Je(t,"ed_hide",{name:r})}
          @click=${()=>this._hide(i)}
        >
          <span class="in">${xi}</span>
        </button>
        <button
          type="button"
          class="icon expand"
          aria-expanded=${s?"true":"false"}
          aria-label=${Je(t,s?"ed_collapse":"ed_expand",{name:r})}
          title=${Je(t,s?"ed_collapse":"ed_expand",{name:r})}
          @click=${o}
        >
          <span class="in">${wi}</span>
        </button>
      </div>
      ${s?this._options(e):Q}
    </div>`}_segment(e,t,i){const r=this._lang,s=void 0===this._config[e]?Ee[e]:this._config[e];return Z`<div class="label">${Je(r,t)}</div>
      <div class="choices" role="group" aria-label=${Je(r,t)}>
        ${i.map(t=>this._choice(`${e}.${t}`,Je(r,`ed_${e}_${t}`),s===t,()=>this._set(e,t)))}
      </div>`}render(){if(!this.hass)return Z``;const e=this._lang,t=this._config,i=this._resolved,r=i.sections.filter(e=>!e.hidden),s=this._order?this._order.map(e=>r.find(t=>t.type===e)).filter(Boolean):r,o=i.sections.filter(e=>e.hidden),a=!1!==t.animations;return Z`<div class="form">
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
          ${$e.map(t=>this._choice(`preset.${t}`,Je(e,`ed_preset_${t}`),i.preset===t,()=>this._pickPreset(t),{thumb:yi[`preset.${t}`]}))}
        </div>
      </div>

      <div class="group">
        <div class="label">${Je(e,"ed_sections")}</div>
        <p class="hint">${Je(e,"ed_sections_hint")}</p>
        <div class="list" role="list">
          ${hi(s,e=>e.type,e=>this._row(e))}
        </div>
        ${o.length?Z`<div class="label minor">${Je(e,"ed_hidden")}</div>
              <div class="choices adds">
                ${o.map(t=>{const i=Je(e,`section_${t.type}`);return Z`<button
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
          ${this._choice("animations.on",Je(e,"ed_on"),a,()=>this._set("animations",!0))}
          ${this._choice("animations.off",Je(e,"ed_off"),!a,()=>this._set("animations",!1))}
        </div>
      </details>

      ${i.warnings.length?Z`<div class="warnings" role="status">
            <b>${Je(e,"ed_warnings")}</b>
            <ul>
              ${i.warnings.map(t=>Z`<li data-warning=${t.code}>
                    ${Je(e,`warn_${t.code}`,{where:t.where})}
                  </li>`)}
            </ul>
          </div>`:Q}
    </div>`}}$i.properties={hass:{attribute:!1},_config:{state:!0},_entries:{state:!0},_day:{state:!0},_open:{state:!0},_dragging:{state:!0},_order:{state:!0}},$i.styles=p`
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
  `;const ki=[["solarsplit-card",ti],["solarsplit-card-editor",$i]];for(const[e,t]of ki)customElements.get(e)||customElements.define(e,t);const Ai=window;Ai.customCards=Ai.customCards||[];const Si={type:"solarsplit-card",name:"SolarSplit",description:(document.documentElement.lang||navigator.language||"").toLowerCase().startsWith("es")?"Cómo se aprovecha el excedente: puntuación del día, reparto ahora, cargas y objetivos.":"How well the surplus is used: day score, split now, loads and objectives.",preview:!0,documentationURL:"https://github.com/horizonteroot/ha-solarsplit"};Ai.customCards.some(e=>e.type===Si.type)||Ai.customCards.push(Si);
