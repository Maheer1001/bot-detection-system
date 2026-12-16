import numpy as np

def extract_features(time,x,y):
    #i.e. for a file/set of files, pass in time,x,y as arrays, get array of feature values as described below
    #TODO: Double check values returned are useful/feasible for SVM
    time = np.asarray(time,dtype=float)
    x = np.asarray(x,dtype=float)
    y = np.asarray(y,dtype=float)

    dt = np.diff(time)
    dx = np.diff(x)
    dy = np.diff(y)

    #Filter out unordered samples
    if np.any(dt <= 0):
        return None
    
    distance = np.hypot(dx,dy)
    velocity = distance / dt
    acceleration = np.diff(velocity) / ( (dt[:-1] + dt[1:]) / 2)

    #Calculate angles only between non-stationary movements
    vectors = np.column_stack((dx,dy))[distance > 0]

    if len(vectors) >= 2:
        angles = np.arctan2(vectors[:,1],vectors[:,0])
        turns = np.abs(np.arctan2(np.sin(np.diff(angles)),np.cos(np.diff(angles))))
        mean_turn = np.mean(turns)
    else:
        mean_turn = 0.0

    path_length = np.sum(distance)
    displacement = np.hypot(x[-1] - x[0],y[-1] - y[0])

    features = np.array([
        np.mean(velocity),                          #mean velocity
        np.std(velocity),                           #standard deviation of velocity
        np.max(velocity),                           #max velocity
        np.mean(np.abs(acceleration)),              #mean |acceleration| 
        mean_turn,                                  #mean turning angle                                 
        displacement / max(path_length,1e-8)        #path efficiency i.e. perfect travel has score 1
    ])

    return features