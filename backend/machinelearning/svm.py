from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import OneClassSVM
from typing import Literal      #Just to resolve typing wrt gamma
from sklearn.svm import SVC
from .feature_extraction import extract_features
import numpy as np
import joblib

#Builds a one-class SVM (no training) for training to be parsed in
#NOTE: NOT IN USE ATM, USE SVC
def create_model_one_class_svm(nu: float = 0.05,gamma: float | Literal['scale','auto'] = "scale") -> Pipeline:
    return Pipeline([("scaler",StandardScaler()),("svm",OneClassSVM(kernel="rbf",nu=nu,gamma=gamma))])

#C = regularisation parameter
def create_model_svc(C=1.0,gamma: float | Literal['scale','auto'] ='scale'):
    model = Pipeline([("scaler",StandardScaler()),("classifier",SVC(kernel="rbf",C=C,gamma=gamma))])
    return model

#model = from create_model_svc
#X_train = 2D np.ndarray of features
#y_train = np.ndarray of class labels
def train_model_svc(model : Pipeline,X_train : np.ndarray,y_train : np.ndarray):
    model.fit(X_train,y_train)
    return model

#X_test = 2D [np.ndarray] of unseen features
def predict_svc(model,X_test):
    return model.predict(X_test)


#time,x,y = 1D np.ndarray of a single session/file
#sample_time_seconds = float, how long each sample should be in seconds
def split_samples(time,x,y,sample_time_seconds=1.0):
    if len(time) == 0:
        return []
    samples = []
    #To make timestamps relative to start of session rather than whatever bollocks the researchers were on about
    time = time - time[0]
    sample_ids = np.floor(time / sample_time_seconds).astype(int)

    for sample_id in np.unique(sample_ids):
        bool_mask = sample_ids == sample_id
        #Discard samples with observations < 3
        if np.sum(bool_mask) < 3:
            continue
        samples.append((time[bool_mask],x[bool_mask],y[bool_mask]))

    #returns list of (times,xs,ys)
    return samples

#Parse in times,xs,ys from CSVs/DB pretty please :)
def sessions_to_samples(human_sessions,bot_sessions):
    human_samples = []
    bot_samples = []

    for time,x,y in human_sessions:
        human_samples.extend(split_samples(time,x,y))

    for time,x,y in bot_sessions:
        bot_samples.extend(split_samples(time,x,y))

    return human_samples,bot_samples

#i.e. parse into SVM-readable format
def prepare_dataset(human_samples,bot_samples):
    #X = feature vectors, y = class labels
    X,y = [],[]
    for samples,label in [(human_samples,0),(bot_samples,1)]:
        for time,x_pos,y_pos in samples:
            if len(time) < 3:
                continue
            features = extract_features(time,x_pos,y_pos)
            if features is None:
                continue
            if not np.all(np.isfinite(features)):
                continue
            X.append(features)
            y.append(label)

    return (np.asarray(X,dtype=float).reshape(-1,6),np.asarray(y,dtype=int))

#NOTE: CHANGE model_path FOR BOTH FUNCTIONS FOR WHERE MODEL IS ACTUALLY STORED

def do_training(human_samples,bot_samples,model_path="mouse_model.joblib"):
    X,y = prepare_dataset(human_samples,bot_samples)
    if len(np.unique(y)) != 2:
        raise ValueError("Cannot find valid values for both classes")
    print("Total training samples:",len(X))
    print("No. of human samples:",np.sum(y==0))
    print("No. of bot samples:",np.sum(y==1))
    model = create_model_svc()
    model = train_model_svc(model,X,y)

    #serialises classifier into one file
    joblib.dump(model,model_path)
    return model


def load_model_svc(model_path="mouse_model.joblib"):
    return joblib.load(model_path)