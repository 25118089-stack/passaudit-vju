const WORDS=["password","matkhau","admin","qwerty","iloveyou","anhyeuem","vietnam"];
function check(s){
 const l=s.toLowerCase(), plain=l.replace(/[@4]/g,"a").replace(/0/g,"o").replace(/[1!]/g,"i").replace(/3/g,"e").replace(/[$5]/g,"s");
 const r=[];
 if(s.length<12) r.push("Ngắn hơn 12 ký tự");
 if(WORDS.some(w=>l.includes(w))) r.push("Chứa từ phổ biến");
 else if(WORDS.some(w=>plain.includes(w))) r.push("Từ phổ biến đã thay ký tự (a→@...)");
 if(/qwer|asdf|zxcv|1234|1qaz/.test(l)) r.push("Mẫu bàn phím / dãy liên tiếp");
 if(/(19|20)\d\d|(0[1-9]|[12]\d|3[01])(0[1-9]|1[0-2])\d\d/.test(s)) r.push("Giống năm hoặc ngày tháng");
 if(/(.)\1\1/.test(s)) r.push("Lặp một ký tự từ 3 lần");
 return r;
}
if(typeof document!=="undefined") pw.oninput=()=>{
 const r=pw.value?check(pw.value):[];
 out.replaceChildren(...(pw.value&&!r.length?["Không thấy mẫu yếu đã biết (không bảo đảm an toàn)"]:r).map(t=>Object.assign(document.createElement("li"),{textContent:t})));
};
if(typeof module!=="undefined") module.exports=check;
