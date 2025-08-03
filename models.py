from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text, Float
from sqlalchemy.orm import relationship, declarative_base
from sqlalchemy.dialects.postgresql import INET

Base = declarative_base()

class Network(Base):
    __tablename__ = 'networks'

    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)

    nodes = relationship("Node", back_populates="network")
    links = relationship("Link", back_populates="network")
    groups = relationship("Group", back_populates="network")


class Group(Base):
    __tablename__ = 'groups'

    id = Column(Integer, primary_key=True)
    network_id = Column(Integer, ForeignKey('networks.id'), nullable=True)
    title = Column(String, nullable=True)

    network = relationship("Network", back_populates="groups")
    nodes = relationship("Node", back_populates="group")


class Node(Base):
    __tablename__ = 'nodes'

    id = Column(Integer, primary_key=True)
    type = Column(String, nullable=False)
    network_id = Column(Integer, ForeignKey('networks.id'), nullable=True)
    group_id = Column(Integer, ForeignKey('groups.id'), nullable=True)
    x = Column(Float, nullable=True)
    y = Column(Float, nullable=True)

    network = relationship("Network", back_populates="nodes")
    group = relationship("Group", back_populates="nodes")
    interfaces = relationship("Interface", back_populates="node")
    outgoing_links = relationship("Link", foreign_keys='Link.source_id', back_populates="source")
    incoming_links = relationship("Link", foreign_keys='Link.destination_id', back_populates="destination")
    messages_sent = relationship("Message", foreign_keys='Message.source_id', back_populates="source")


class Link(Base):
    __tablename__ = 'links'

    source_id = Column(Integer, ForeignKey('nodes.id'), primary_key=True)
    destination_id = Column(Integer, ForeignKey('nodes.id'), primary_key=True)
    description = Column(Text, nullable=True)
    network_id = Column(Integer, ForeignKey('networks.id'), nullable=True)

    network = relationship("Network", back_populates="links")
    source = relationship("Node", foreign_keys=[source_id], back_populates="outgoing_links")
    destination = relationship("Node", foreign_keys=[destination_id], back_populates="incoming_links")


class Interface(Base):
    __tablename__ = 'interfaces'

    id = Column(Integer, primary_key=True)
    node_id = Column(Integer, ForeignKey('nodes.id'), nullable=False)
    ip = Column(String, nullable=False)

    node = relationship("Node", back_populates="interfaces")


class Message(Base):
    __tablename__ = 'messages'

    id = Column(Integer, primary_key=True)
    date = Column(DateTime, nullable=False)
    source_id = Column(Integer, ForeignKey('nodes.id'), nullable=False)
    type = Column(String, nullable=False)
    message = Column(Text, nullable=False)

    source = relationship("Node", back_populates="messages_sent")
