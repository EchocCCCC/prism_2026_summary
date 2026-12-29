// Lighting follows the time on the selected message. Do not assume the
// earliest one was sent in daylight or the latest one after sunset.
function clockScene(){
 return afterHours?['watchlight','midnight']:['daydesk','paper']
}
function bindClockMoments(){
 stage.querySelector('.mount .figure strong').textContent=P[clockChoice].slice(-5);
 for(const button of stage.querySelectorAll('[data-clock-choice]')){
  const choice=button.dataset.clockChoice;
  button.setAttribute('aria-pressed',choice===clockChoice);
  button.onclick=()=>{
   if(choice===clockChoice||stage.inert)return;
   const focused=button.matches(':focus-visible');
   clockChoice=choice;
   afterHours=darkAt(P[choice]);
   scenes.clock=clockScene();
   // Refresh the chapter in place, retaining the same desk, lens and island.
   // This mounts the coffee close-up only for a nighttime record.
   go('clock',true);
   if(focused)stage.querySelector('[data-clock-choice][aria-pressed=true]').focus({preventScroll:true})
  }
 }
}
