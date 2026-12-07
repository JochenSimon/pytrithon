from time import sleep
from queue import Queue, Empty
from threading import Thread
import socket
import pickle
from .pytriontology import *
from .server import cleanup_nexus
from .tree import Tree

class NexusMediator(Thread):
  daemon = True
  direct = False
  def __init__(self, host, port, core=None, moni=None, nexus=None):
    super().__init__()
    self.core = core
    self.moni = moni
    self.nexus = nexus
    self.queue = Queue()
    self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    self.sock.connect((host, port))
    self.rfile = self.sock.makefile("br")
    self.wfile = self.sock.makefile("bw", 0)

    try:
      if core:
        pickle.dump(AgentStarted(self.core.agent.name), self.wfile, protocol=2)
      if moni:
        pickle.dump(MonipulatorAvailable(), self.wfile, protocol=2)
      if nexus:
        pickle.dump(ConnectNexus(self.nexus.name), self.wfile, protocol=2)

      primal = False
      while 1:
        primal = pickle.load(self.rfile)
        if isinstance(primal, AgentNamed):
          self.core.agent.name = primal.agent
        elif isinstance(primal, MonipulatorConnected):
          self.nexusname = primal.nexus
          self.moni.id = primal.moniid
          self.moni.connected = True
        elif isinstance(primal, NexusConnected):
          self.nexus.name = primal.name
          self.nexus.nametree.tree = primal.nametree
          for name in Tree(primal.nametree).flat:
            if name != primal.name:
              self.nexus.nexi[name] = self
          for agent in primal.agentlist:
            self.nexus.agentlist.append(agent)
          for agent in primal.agents:
            self.nexus.agents[agent] = self
          self.nexus.deadagents = primal.deadagents
          for moni in primal.monis:
            self.nexus.monis[moni] = self
          self.nexus.deadmonis = primal.deadmonis
          self.nexus.task = primal.task
          self.nexus.tasklisteners.update(primal.tasklist)
          self.nexus.invocationlisteners.update(primal.involist)
          self.nexus.communicationlisteners.update(primal.commlist)
          self.nexus.eventlisteners.update(primal.eventlist)
        break
    except (EOFError, ConnectionResetError, ConnectionAbortedError, BrokenPipeError, TimeoutError, OSError, pickle.UnpicklingError):
      return

    if self.nexus:
      self.running = True
      self.start()
    else:
      self.sock.setblocking(0)
      self.receive = self.receive_direct

  def send(self, obj):
    try:
      pickle.dump(obj, self.wfile, protocol=2)
    except (EOFError, ConnectionResetError, ConnectionAbortedError, BrokenPipeError, TimeoutError, OSError, pickle.UnpicklingError):
      self.send = lambda o: None
      if self.nexus.nametree.parent(self.nexus.name) in self.nexus.nametree.nodes:
        cleanup_nexus(self.nexus.nametree.parent(self.nexus.name), self.nexus)
        self.running = False

  def receive(self):
    try:
      return self.queue.get(False)
    except Empty:
      return None

  def receive_direct(self):
    try:
      return pickle.load(self.rfile)
    except TypeError:
      return None
    except (EOFError, ConnectionResetError, ConnectionAbortedError, BrokenPipeError, TimeoutError, OSError, pickle.UnpicklingError):
      return None

  def run(self):
    while self.running:
      try:
        self.nexus.server.queue.put(pickle.load(self.rfile))
      except (EOFError, ConnectionResetError, ConnectionAbortedError, BrokenPipeError, TimeoutError, OSError, pickle.UnpicklingError):
        if self.nexus.nametree.parent(self.nexus.name) in self.nexus.nametree.nodes:
          cleanup_nexus(self.nexus.nametree.parent(self.nexus.name), self.nexus)
        return
