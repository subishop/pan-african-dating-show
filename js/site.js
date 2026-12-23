(function(){
var b=document.querySelector(".menu-btn"),n=document.getElementById("nav");
if(b)b.addEventListener("click",function(){
var o=b.getAttribute("aria-expanded")!=="true";
b.setAttribute("aria-expanded",o);n.classList.toggle("open",o);
});
document.querySelectorAll("form[data-ok]").forEach(function(f){
var m=f.querySelector(".msg");
function say(t,e){m.textContent=t;m.className="msg"+(e?" err":"")}
f.addEventListener("submit",function(e){
e.preventDefault();
var u=window.PDS_FORM_ENDPOINT;
if(!u)return say("Thanks. This preview site is not connected yet, so your details were not sent.");
var d={form:f.dataset.form};
new FormData(f).forEach(function(v,k){d[k]=v});
fetch(u,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(d)})
.then(function(r){if(!r.ok)throw 0;f.reset();say(f.dataset.ok)})
.catch(function(){say("Sorry, something went wrong. Please try again.",1)});
});
});
})();
