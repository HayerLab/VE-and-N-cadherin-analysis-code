%% Load data 
close all;clear;clc;

datadir='D:\2024.11.2_Cell tracking_WT_C5C2_OE_KO\Raw\Results\coordination_analysis_200619_64';

SF=1;
EF=25;



for rows=2:7
    for cols=2:6
        load([datadir,filesep,num2str(rows),'_',num2str(cols),'_1_coordination_analysis100µm_1-25.mat']);
        numcellind=find(~isnan(tracedata(:,SF,1)));
        numcell(rows,cols)=length(numcellind);
        allframetracks=find(~isnan(tracedata(:,SF,1)).*(~isnan(tracedata(:,EF,1)))); % tracks going through all frames SF:EF
       
        numtracks(rows,cols)=length(allframetracks);
        frontcoor(rows,cols)=nanmean(vect(tracedata(allframetracks,SF:EF,11)));
        lateralcoor(rows,cols)=nanmean(vect(tracedata(allframetracks,SF:EF,12)));
        backcoor(rows,cols)=nanmean(vect(tracedata(allframetracks,SF:EF,13)));
        allcoor(rows,cols)=nanmean(vect(tracedata(allframetracks,SF:EF,14)));
        velocity(rows,cols)=nanmean(vect(tracedata(allframetracks,SF:EF,10)));% in pixels per frame *6*1.62; % in µm/h, 1.62µm/pixel, 6 frames per hour
             
    end
end
%%
% Area of 4x IX?field is 1.62µm*2160 x 1.62µm*2160 = 12.24 mm^2
density=numcell./11;
velocity = velocity * 12 * 1.62;

