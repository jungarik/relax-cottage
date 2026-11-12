"""Hollow drainage pipe with one socket.
DN, s, D, t follow the user's supplied drawing in millimetres.
Seal collar axial positions, bore clearance and chamfer are preview assumptions.
t is NOT an insertion-depth instruction.
"""
import math
import numpy as np

ROWS={32:(1.8,44,40),40:(1.8,53,55),50:(1.8,63,56),
      75:(1.9,88,61),90:(2.2,105,58),110:(2.7,125,76),
      125:(3.1,143,82),160:(3.9,181,90)}

def socket_pipe_mesh(start,end,dn,properties=None,segments=64):
    s,D,t=ROWS[dn]
    if properties:
        s=properties["WallThicknessMm"]
        D=properties["SocketMaxODMm"]
        t=properties["SocketAxialLengthMm"]
    a=np.array(start,dtype=float);b=np.array(end,dtype=float)
    length=float(np.linalg.norm(b-a));axis=(b-a)/length
    assert length>t/1000, "Pipe is shorter than the specified socket section"
    u=np.cross(axis,[1.,0.,0.])
    if np.linalg.norm(u)<.01: u=np.cross(axis,[0.,1.,0.])
    u/=np.linalg.norm(u);v=np.cross(axis,u)
    r=dn/2000;inner=r-s/1000
    socket_bore=r+.0001 # 0.2 mm diametral clearance: illustrative, not drawing data.
    barrel=socket_bore+s/1000;bead=D/2000;T=t/1000
    stations=[(0,barrel,socket_bore),
              (.06*T,barrel,socket_bore),(.07*T,bead,socket_bore),
              (.25*T,bead,socket_bore),(.26*T,barrel,socket_bore),
              (.86*T,barrel,socket_bore),(T,r,inner),
              (length-.001,r,inner),(length,r-.0005,inner)]
    vertices=[];faces=[]
    for x,outer,bore in stations:
        for radius in (outer,bore):
            for k in range(segments):
                p=a+axis*x+(u*math.cos(k*math.tau/segments)+v*math.sin(k*math.tau/segments))*radius
                vertices.append(tuple(p))
    for j in range(len(stations)-1):
        for ring in (0,1):
            for k in range(segments):
                p=j*2*segments+ring*segments
                q=(j+1)*2*segments+ring*segments
                f=(p+k,p+(k+1)%segments,q+(k+1)%segments,q+k)
                faces.append(f if ring==0 else f[::-1])
    for j in (0,len(stations)-1):
        for k in range(segments):
            p=j*2*segments
            f=(p+k,p+segments+k,p+segments+(k+1)%segments,p+(k+1)%segments)
            faces.append(f if j==0 else f[::-1])
    # Verify drawing-controlled OD, wall and socket boundary, separately from end bevel.
    assert abs(max(row[1] for row in stations)*2000-D)<1e-7
    assert abs((stations[6][1]-stations[6][2])*1000-s)<1e-7
    assert abs(stations[6][0]*1000-t)<1e-7
    return vertices,faces
