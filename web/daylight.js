// Lighting follows the time on the selected message. Do not assume the
// earliest one was sent in daylight or the latest one after sunset.
let clockChoice='early',afterHours=darkAt(P.early);
function clockScene(){
 return afterHours?['watchlight','midnight']:['daydesk','paper']
}
function setClockChoice(choice){
 clockChoice=choice;
 afterHours=darkAt(P[choice]);
 scenes.clock=clockScene();
}
function showClockMoment(choice){
 if(choice===clockChoice||stage.inert)return;
 setClockChoice(choice);
 // Keep the same physical desk and camera when changing its light.
 go('clock',true)
}
function bindClockMoments(){
 stage.querySelector('.mount .figure strong').textContent=P[clockChoice].slice(-5);
 for(const button of stage.querySelectorAll('[data-clock-choice]')){
  const choice=button.dataset.clockChoice;
  button.setAttribute('aria-pressed',choice===clockChoice);
  button.onclick=()=>{
   if(choice===clockChoice||stage.inert)return;
   const focused=button.matches(':focus-visible');
   showClockMoment(choice);
   if(focused)stage.querySelector('[data-clock-choice][aria-pressed=true]').focus({preventScroll:true})
  }
 }
}
