def estimate_disk_time(sequence, seek_ms_per_cylinder=0.8, rotational_latency_ms=4.2, transfer_ms=0.5, rpm=7200):
    vals=[seek_ms_per_cylinder,rotational_latency_ms,transfer_ms]
    if any(not isinstance(x,(int,float)) or x<0 for x in vals): raise ValueError('Timing values must be non-negative numbers.')
    movement=sum(abs(sequence[i]-sequence[i-1]) for i in range(1,len(sequence)))
    seek=movement*seek_ms_per_cylinder
    # Inputs are explicit simulation assumptions; rotational latency is average latency supplied by user.
    total_requests=max(0,len(sequence)-1)
    rotation=total_requests*rotational_latency_ms; transfer=total_requests*transfer_ms
    return {'head_movement':movement,'seek_time_ms':round(seek,3),'rotational_latency_ms':round(rotation,3),'transfer_time_ms':round(transfer,3),'total_service_time_ms':round(seek+rotation+transfer,3),'assumptions':{'seek_ms_per_cylinder':seek_ms_per_cylinder,'average_rotational_latency_ms':rotational_latency_ms,'transfer_ms_per_request':transfer_ms,'rpm':rpm}}
