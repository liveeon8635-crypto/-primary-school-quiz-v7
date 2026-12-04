/* Shared context ownership; independent channels never cancel each other. */
(function(global){
  'use strict';
  global.ChangyingAssistantLifecycle=function(readScope,onReset){
    var scope='',generation=0,channels={};
    function sync(){
      var next=JSON.stringify(readScope());
      if(next!==scope){
        scope=next;generation++;
        Object.keys(channels).forEach(function(key){
          if(channels[key].controller)channels[key].controller.abort();
        });
        channels={};onReset();
      }
      return scope;
    }
    return {
      sync:sync,
      capture:function(){sync();return {scope:scope,generation:generation}},
      begin:function(channel){
        sync();channel=channel||'ask';
        var previous=channels[channel];
        if(previous&&previous.controller)previous.controller.abort();
        var controller=typeof AbortController==='function'?new AbortController():null;
        var serial=previous?previous.serial+1:1;
        channels[channel]={serial:serial,controller:controller};
        return {scope:scope,generation:generation,channel:channel,serial:serial,signal:controller?controller.signal:undefined};
      },
      current:function(ticket){
        sync();
        return ticket.scope===scope&&ticket.generation===generation&&
          (!ticket.channel||(channels[ticket.channel]&&channels[ticket.channel].serial===ticket.serial));
      }
    };
  };
})(window);
