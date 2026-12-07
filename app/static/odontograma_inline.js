(() => {
  const wrap=document.getElementById('odontograma-wrap'); if(!wrap) return;
  const dialog=document.getElementById('odonto-dialog');
  const status=document.getElementById('odonto-status'), note=document.getElementById('odonto-note');
  const button=document.getElementById('odonto-save'), feedback=document.getElementById('odonto-feedback');
  const state=JSON.parse(document.getElementById('odonto-state').textContent);
  const colors={saudavel:'#7b9e77',carie:'#bd756b',restauracao:'#c5a162',canal:'#739bb0',fratura:'#c6a263',ausente:'#a5ada4',implante:'#61a5a5',protese:'#9a8fba',mobilidade:'#be9a9e',placa:'#ba946f'};
  let tooth=null, selected=null;
  function paint(element,key) { element.style.setProperty('--tooth-color',colors[key]||'#9aad96'); element.classList.toggle('has-record',!!key); element.title='Dente '+element.dataset.tooth+(key?' · '+key:' · sem registro'); }
  wrap.querySelectorAll('[data-tooth]').forEach(element=>{
    paint(element,state[element.dataset.tooth]?.status);
    element.addEventListener('click',()=>{
      tooth=element.dataset.tooth; selected=element;
      document.getElementById('odonto-dialog-title').textContent='Dente '+tooth;
      status.value=state[tooth]?.status||'saudavel'; note.value=state[tooth]?.note||'';
      dialog.showModal();
    });
  });
  document.getElementById('odonto-cancel').addEventListener('click',()=>dialog.close());
  dialog.addEventListener('click',event=>{if(event.target===dialog){const rect=dialog.getBoundingClientRect();if(event.clientX<rect.left||event.clientX>rect.right||event.clientY<rect.top||event.clientY>rect.bottom)dialog.close();}});
  button.addEventListener('click',async()=>{
    if(!tooth||button.disabled)return;
    button.disabled=true; button.textContent='Salvando…';
    try{
      const payload={tooth,status:status.value,note:note.value};
      const response=await fetch(wrap.dataset.saveUrl,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
      const result=await response.json(); if(!response.ok||!result.ok)throw new Error(result.error||'Não foi possível salvar.');
      state[tooth]={status:payload.status,note:payload.note}; paint(selected,payload.status);
      feedback.textContent='Dente '+tooth+' salvo. O registro estará disponível na próxima abertura.';
      const tbody=document.getElementById('odontograma-tbody');
      if(tbody){let row=[...tbody.querySelectorAll('tr[data-tooth]')].find(row=>row.dataset.tooth===tooth);if(!row){row=document.createElement('tr');row.dataset.tooth=tooth;for(let i=0;i<4;i++)row.appendChild(document.createElement('td'));tbody.querySelector('[data-empty]')?.remove();tbody.prepend(row);} [payload.tooth,payload.status,payload.note,result.row.updated_at].forEach((value,i)=>{if(row.children[i])row.children[i].textContent=value;});}
      dialog.close(); selected.focus();
    }catch(error){feedback.textContent=error.message;alert(error.message);}
    finally{button.disabled=false;button.textContent='Salvar registro';}
  });
})();
