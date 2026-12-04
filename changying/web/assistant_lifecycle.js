/* Shared request ownership. No persistence, feedback requests or model calls. */
(function(global){
  'use strict';
  global.ChangyingAssistantLifecycle=function(readScope,onReset){
    var scope='',generation=0,serial=0,controller=null;
    function sync(){
      var next=JSON.stringify(readScope());
      if(next!==scope){
        scope=next;generation++;serial++;
        if(controller)controller.abort();
        controller=null;onReset();
      }
      return scope;
    }
    return {
      sync:sync,
      begin:function(){
        sync();
        if(controller)controller.abort();
        controller=typeof AbortController==='function'?new AbortController():null;
        return {scope:scope,generation:generation,serial:++serial,signal:controller?controller.signal:undefined};
      },
      current:function(ticket){
        sync();
        return ticket.scope===scope&&ticket.generation===generation&&ticket.serial===serial;
      }
    };
  };
})(window);
