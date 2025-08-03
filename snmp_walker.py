import asyncio
from pysnmp.hlapi.v3arch.asyncio import *
from tabulate import tabulate


async def snmp_interface_table(ip, port, community):
    snmpEngine = SnmpEngine()
    transport = await UdpTransportTarget.create((ip, port))

    # Запрашиваемые поля
    fields = {
        "name": ObjectIdentity("1.3.6.1.2.1.2.2.1.2"),       # ifDescr
        "status": ObjectIdentity("1.3.6.1.2.1.2.2.1.8"),     # ifOperStatus
        "speed": ObjectIdentity("1.3.6.1.2.1.2.2.1.5"),      # ifSpeed
        "mac": ObjectIdentity("1.3.6.1.2.1.2.2.1.6"),        # ifPhysAddress
        "in_octets": ObjectIdentity("1.3.6.1.2.1.2.2.1.10"), # ifInOctets
        "out_octets": ObjectIdentity("1.3.6.1.2.1.2.2.1.16") # ifOutOctets
    }

    # Словарь: интерфейсы по индексу
    interfaces = {}

    for key, oid in fields.items():
        async for _, _, _, varBinds in walk_cmd(
            snmpEngine,
            CommunityData(community, mpModel=0),
            transport,
            ContextData(),
            ObjectType(oid),
            lexicographicMode=False,
        ):
            for varBind in varBinds:
                index = str(varBind[0]).split('.')[-1]
                if index not in interfaces:
                    interfaces[index] = {}
                value = varBind[1]
                if key == "status":
                    interfaces[index][key] = "up" if int(value) == 1 else "down"
                elif key == "mac":
                    interfaces[index][key] = ":".join(["%02x" % x for x in bytes(value)])
                else:
                    interfaces[index][key] = str(value)

    snmpEngine.close_dispatcher()

    # Таблица
    table = []
    for idx in sorted(interfaces.keys(), key=int):
        i = interfaces[idx]
        table.append([
            idx,
            i.get("name", "-"),
            i.get("status", "-"),
            i.get("speed", "-"),
            i.get("mac", "-"),
            i.get("in_octets", "-"),
            i.get("out_octets", "-"),
        ])

    headers = ["Index", "Name", "Status", "Speed", "MAC", "In Bytes", "Out Bytes"]
    print(tabulate(table, headers=headers, tablefmt="grid"))


if __name__ == "__main__":
    asyncio.run(snmp_interface_table("127.0.0.7", 1612, "public"))
