/*
 * Offline policy regression. No ROS node, joystick, socket or motor endpoint.
 * The test reads the same ONNX file for both builds.
 */
#include <unordered_map>
#include <cstring>
#include <stdexcept>
#include <iostream>
#include <fstream>
#include <cmath>
#include "s10_policy_runner.hpp"

static void check(bool ok,const char *why){if(!ok)throw std::runtime_error(why);}
int main(int argc,char**argv){
    if(argc!=4)return 64;
    const bool changed=std::string(argv[2])=="edited";
    const float kp[4]={changed?80.125f:80.0f,80.0f,80.0f,0.0f};
    const float kd[4]={changed?2.0625f:2.0f,2.0f,2.0f,0.8f};
    std::ofstream out(argv[3],std::ios::binary);
    check(!!out,"cannot open test log");
    S10PolicyRunner policy("offline_regression",argv[1]);
    RobotBasicState obs(16);
    UserCommand input{};
    policy.OnEnter();
    // Exercise the ramp and steady state on fixed synthetic observations.
    // The returned actions go only to the binary comparison file.
    for(int step=0;step<165;++step){
        for(int k=0;k<16;++k){
            obs.joint_pos(k)=float(.06*std::sin((k+1)*.014*step));
            obs.joint_vel(k)=float(.02*std::cos(.04*(k+1+step)));
        }
        const auto output=policy.getRobotAction(obs,input);
        const auto eq=[](float a,float b){return std::abs(a-b)<.00003f;};
        for(int k=0;k<16;++k){
            float a=step<150?float(kp[k%4]*(.2+.8*float(step/150.0))):kp[k%4];
            float b=step<150?float(kd[k%4]*1.5):kd[k%4];
            check(eq(output.kp(k),a),"kp mismatch");
            check(eq(output.kd(k),b),"kd mismatch");
            for(float v:{output.goal_joint_pos(k),output.goal_joint_vel(k),output.tau_ff(k),output.kp(k),output.kd(k)}){
                check(std::isfinite(v),"non-finite policy output");
                out.write(reinterpret_cast<const char*>(&v),sizeof(v));
            }
        }
        if(step==0||step==149||step==150||step==164){
            std::cout<<"step="<<step<<" kp[0]="<<output.kp(0)<<" kd[0]="<<output.kd(0)<<'\n';
        }
    }
    std::cout<<"PASS 165 inference steps x 16 joints x 5 returned fields\n";
}
